import asyncio
from collections.abc import AsyncGenerator
from datetime import datetime, timezone
from decimal import Decimal
import json
import logging
import re
import time
from typing import Any
import uuid

from openai import AsyncOpenAI
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models.inquiry import Inquiry
from app.models.quote import Quote
from app.services.agent_tools import (
    AGENT_TOOLS_SCHEMA,
    ToolExecutionResult,
    execute_agent_tool,
)
from app.services.pricing_engine import QuoteCalculationResult

logger = logging.getLogger(__name__)

_PLACEHOLDER_LLM_KEYS = {"", "sk-your-deepseek-api-key", "your-api-key"}
ALLOWED_LLM_HOSTS = {
    "api.deepseek.com",
    "api.openai.com",
    "api.siliconflow.cn",
    "dashscope.aliyuncs.com",
}
MAX_TOOL_ROUNDS = 5

TONE_INSTRUCTIONS: dict[str, str] = {
    "formal": "Use a formal, polished B2B export business tone.",
    "friendly": "Use a warm, approachable, relationship-building B2B export tone.",
    "negotiate": "Use a persuasive, value-focused commercial negotiation tone highlighting volume discounts and reliability.",
}


def is_llm_configured(override_api_key: str | None = None) -> bool:
    key = (override_api_key if override_api_key is not None else settings.llm_api_key).strip()
    return key not in _PLACEHOLDER_LLM_KEYS


def format_sse(event: str, data: Any) -> str:
    payload = json.dumps(data, ensure_ascii=False, default=str)
    return f"event: {event}\ndata: {payload}\n\n"


async def generate_quote_no(db: AsyncSession) -> str:
    today = datetime.now(timezone.utc).strftime("%Y%m%d")
    prefix = f"QT-{today}-"
    count = await db.scalar(
        select(func.count(Quote.id)).where(Quote.quote_no.like(f"{prefix}%"))
    )
    seq = int(count or 0) + 1
    while True:
        candidate = f"{prefix}{seq:03d}"
        exists = await db.scalar(select(Quote.id).where(Quote.quote_no == candidate))
        if exists is None:
            return candidate
        seq += 1


async def upsert_quote_from_calculation(
    db: AsyncSession,
    inquiry_id: uuid.UUID,
    calc: QuoteCalculationResult,
    destination_port: str | None,
) -> Quote:
    existing = await db.scalar(
        select(Quote)
        .where(Quote.inquiry_id == inquiry_id)
        .order_by(Quote.created_at.desc())
        .limit(1)
    )
    items_json = [item.to_quote_item_dict() for item in calc.items]

    if existing is not None:
        existing.incoterm = calc.incoterm
        existing.destination_port = destination_port
        existing.currency = calc.currency
        existing.exchange_rate = calc.exchange_rate
        existing.items = items_json
        existing.extra_fee = calc.extra_fee
        existing.total_amount = calc.total_amount
        existing.total_cbm = calc.total_cbm
        existing.total_weight_kg = calc.total_weight_kg
        await db.commit()
        await db.refresh(existing)
        return existing

    quote = Quote(
        inquiry_id=inquiry_id,
        quote_no=await generate_quote_no(db),
        incoterm=calc.incoterm,
        destination_port=destination_port,
        currency=calc.currency,
        exchange_rate=calc.exchange_rate,
        items=items_json,
        extra_fee=calc.extra_fee,
        total_amount=calc.total_amount,
        total_cbm=calc.total_cbm,
        total_weight_kg=calc.total_weight_kg,
    )
    db.add(quote)
    await db.commit()
    await db.refresh(quote)
    return quote


def _quote_to_sse_payload(quote: Quote) -> dict[str, Any]:
    return {
        "quote_id": str(quote.id),
        "quote_no": quote.quote_no,
        "incoterm": quote.incoterm,
        "destination_port": quote.destination_port,
        "currency": quote.currency,
        "exchange_rate": float(quote.exchange_rate),
        "extra_fee": float(quote.extra_fee),
        "items": quote.items,
        "total_amount": float(quote.total_amount),
        "total_cbm": float(quote.total_cbm),
        "total_weight_kg": float(quote.total_weight_kg),
    }


def _dedupe_citations(citations: list[dict[str, Any]]) -> list[dict[str, Any]]:
    seen: set[tuple[str, int, str]] = set()
    unique: list[dict[str, Any]] = []
    for item in citations:
        key = (
            str(item.get("doc_name", "")),
            int(item.get("page_number", 1)),
            str(item.get("snippet", ""))[:80],
        )
        if key not in seen:
            seen.add(key)
            unique.append(item)
    return unique


def _heuristic_extract_intent(raw_email: str) -> dict[str, Any]:
    """Deterministic fallback intent parser used when LLM_API_KEY is not configured."""
    lower = raw_email.lower()
    if any(w in lower for w in ("estimado", "cotización", "saludos", "unidades", "enchufe")):
        lang = "Spanish"
        translated_zh = "【演示模式解析】西班牙语客户询盘：请求产品阶梯报价、认证与交期确认。"
    elif any(w in lower for w in ("sehr geehrte", "preisanfrage", "stück", "grüßen", "angebot")):
        lang = "German"
        translated_zh = "【演示模式解析】德语客户询盘：请求太阳能路灯正式报价、箱规与样品信息。"
    elif any(w in lower for w in ("bonjour", "devis", "cordialement")):
        lang = "French"
        translated_zh = "【演示模式解析】法语客户询盘：请求正式报价与产品规格确认。"
    else:
        lang = "English"
        translated_zh = "【演示模式解析】英语客户询盘：请求户外灯具/储能产品正式报价、箱规与认证信息。"

    incoterm = "FOB"
    if "cif" in lower:
        incoterm = "CIF"
    elif "exw" in lower:
        incoterm = "EXW"

    port_match = re.search(
        r"(?:fob|cif|exw)\s+([A-Z][a-zA-Z]+)", raw_email, flags=re.IGNORECASE
    )
    destination_port = port_match.group(1) if port_match else "Shenzhen"

    email_match = re.search(r"[\w.+-]+@[\w-]+\.[\w.-]+", raw_email)
    customer_email = email_match.group(0) if email_match else None

    items: list[dict[str, Any]] = []
    # Match lines like "50W ... 500 pcs" or "100 unidades ... 1000W"
    patterns = [
        (r"50w.*?(?:floodlight|投光灯)|(?:floodlight|投光灯).*?50w", "50W IP66 waterproof LED floodlight", 500),
        (r"150w.*?(?:high\s*bay|ufo|工矿灯)", "150W UFO LED High Bay Light", 200),
        (r"1000w.*?(?:power\s*station|energ[ií]a|储能)|(?:power\s*station|energ[ií]a).*?1000w", "1000W LiFePO4 Portable Power Station", 100),
        (r"100w.*?(?:solar\s*panel|panel\s*solar|太阳能板)|(?:solar\s*panel|panel\s*solar).*?100w", "100W Foldable Solar Panel", 100),
        (r"60w.*?(?:street\s*light|straßenleuchte|路灯)|(?:street\s*light|straßenleuchte).*?60w", "60W Solar LED Street Light", 300),
    ]
    for regex, query_text, default_qty in patterns:
        if re.search(regex, lower, flags=re.IGNORECASE | re.DOTALL):
            qty_match = re.search(
                r"(\d{2,5})\s*(?:pcs|units|unidades|stück|stk|套|台)",
                lower,
            )
            qty = int(qty_match.group(1)) if qty_match else default_qty
            items.append({"query": query_text, "qty": qty})

    # Refine per-line quantities when multiple items appear on separate lines
    if len(items) > 1:
        line_qtys = re.findall(r"(\d{2,5})\s*(?:pcs|units|unidades|stück|stk)", lower)
        for idx, item in enumerate(items):
            if idx < len(line_qtys):
                item["qty"] = int(line_qtys[idx])

    if not items:
        items.append({"query": "50W LED floodlight", "qty": 100})

    questions: list[str] = []
    if any(k in lower for k in ("ce", "rohs", "un38.3", "msds", "certif")):
        questions.append("Certification confirmation (CE / RoHS / UN38.3)")
    if any(k in lower for k in ("lead time", "plazo", "liefer", "交期")):
        questions.append("Production lead time")
    if any(k in lower for k in ("oem", "logo", "sample", "muster")):
        questions.append("OEM / Sample policy")

    return {
        "customer_name": "",
        "customer_email": customer_email,
        "detected_lang": lang,
        "translated_zh": translated_zh,
        "parsed_intent": {
            "incoterm": incoterm,
            "destination_port": destination_port,
            "urgency": "normal",
            "items": items,
            "questions": questions,
            "missing_info": [],
        },
    }


def _build_demo_reply(
    lang: str,
    tone: str,
    quote: Quote | None,
    citations: list[dict[str, Any]],
) -> str:
    quote_lines: list[str] = []
    if quote is not None:
        for item in quote.items:
            quote_lines.append(
                f"- {item['sku']} ({item['name_en']}): {item['qty']} pcs × "
                f"{quote.currency} {item['unit_price']:.2f} = {quote.currency} {item['subtotal']:.2f} "
                f"({item['cartons']} ctns, {item['cbm']:.4f} CBM, {item['weight_kg']:.2f} kg)"
            )
        summary_block = (
            f"Quotation No.: {quote.quote_no}\n"
            f"Trade Term: {quote.incoterm} {quote.destination_port or ''}\n"
            + "\n".join(quote_lines)
            + f"\nExtra / Freight Fee: {quote.currency} {float(quote.extra_fee):.2f}\n"
            + f"Total Amount: {quote.currency} {float(quote.total_amount):.2f}\n"
            + f"Total Volume & Weight: {float(quote.total_cbm):.4f} CBM / {float(quote.total_weight_kg):.2f} kg"
        )
    else:
        summary_block = "We are preparing your customized quotation based on your requested specifications."

    citation_note = ""
    if citations:
        citation_note = "\n\nReference Notes:\n" + "\n".join(
            f"- [{c['doc_name']} p.{c['page_number']}]: {c['snippet']}" for c in citations[:3]
        )

    if lang == "Spanish":
        greeting = "Estimado cliente," if tone == "formal" else "¡Hola! Muchas gracias por su consulta,"
        return (
            f"{greeting}\n\n"
            "Gracias por contactarnos. A continuación le presentamos nuestra cotización formal "
            "calculada según nuestra tarifa escalonada vigente:\n\n"
            f"{summary_block}{citation_note}\n\n"
            "Quedamos a su disposición para enviar la factura proforma (PI) y coordinar muestras u OEM.\n\n"
            "Saludos cordiales,\nTradeFlow Export Sales Team"
        )
    if lang == "German":
        greeting = "Sehr geehrte Damen und Herren," if tone == "formal" else "Hallo und vielen Dank für Ihre Anfrage,"
        return (
            f"{greeting}\n\n"
            "vielen Dank für Ihre Preisanfrage. Nachfolgend erhalten Sie unser verbindliches Angebot "
            "inklusive Verpackungsdaten (CBM & Bruttogewicht):\n\n"
            f"{summary_block}{citation_note}\n\n"
            "Für Rückfragen oder Musterversand stehen wir Ihnen jederzeit gerne zur Verfügung.\n\n"
            "Mit freundlichen Grüßen,\nTradeFlow Export Sales Team"
        )

    greeting = (
        "Dear Valued Customer,"
        if tone == "formal"
        else "Hi there, thanks for reaching out!"
        if tone == "friendly"
        else "Dear Partner, thank you for your RFQ — we have prepared our most competitive tier pricing:"
    )
    return (
        f"{greeting}\n\n"
        "Thank you for your inquiry. Please find our deterministic quotation and shipping summary below:\n\n"
        f"{summary_block}{citation_note}\n\n"
        "Please let us know if you would like us to issue the formal Proforma Invoice (PI) or arrange samples.\n\n"
        "Best regards,\nTradeFlow Export Sales Team"
    )


async def _load_or_create_inquiry(
    db: AsyncSession,
    owner_id: str,
    raw_email: str,
    inquiry_id: uuid.UUID | None,
) -> Inquiry:
    if inquiry_id is not None:
        existing = await db.scalar(
            select(Inquiry).where(
                Inquiry.id == inquiry_id,
                Inquiry.owner_id == owner_id,
            )
        )
        if existing is not None:
            existing.raw_email = raw_email
            await db.commit()
            await db.refresh(existing)
            return existing

    inquiry = Inquiry(
        owner_id=owner_id,
        raw_email=raw_email,
        status="pending",
    )
    db.add(inquiry)
    await db.commit()
    await db.refresh(inquiry)
    return inquiry


async def analyze_inquiry_stream(
    db: AsyncSession,
    owner_id: str,
    raw_email: str,
    tone: str = "formal",
    inquiry_id: uuid.UUID | None = None,
    llm_api_key_override: str | None = None,
    llm_base_url_override: str | None = None,
    llm_model_override: str | None = None,
) -> AsyncGenerator[str, None]:
    """3-step Agent pipeline yielding SSE events strictly matching SCHEMA.md."""
    started_at = time.perf_counter()
    prompt_tokens = 0
    completion_tokens = 0

    override_key = (llm_api_key_override or "").strip()
    effective_api_key = override_key or settings.llm_api_key.strip()
    effective_base_url = (llm_base_url_override or "").strip() or settings.llm_base_url
    effective_model = (llm_model_override or "").strip() or settings.llm_model

    try:
        inquiry = await _load_or_create_inquiry(db, owner_id, raw_email, inquiry_id)

        has_llm_key = (
            is_llm_configured(override_key)
            if override_key
            else is_llm_configured()
        )
        if not has_llm_key:
            async for event_str in _run_demo_mode_pipeline(
                db=db,
                owner_id=owner_id,
                inquiry=inquiry,
                raw_email=raw_email,
                tone=tone,
                started_at=started_at,
            ):
                yield event_str
            return

        client = AsyncOpenAI(
            api_key=effective_api_key,
            base_url=effective_base_url,
        )
        try:
            # =====================================================
            # Step 1: JSON Mode intent extraction & Chinese translation
            # =====================================================
            intent_resp = await client.chat.completions.create(
                model=effective_model,
                response_format={"type": "json_object"},
                temperature=0.1,
                messages=[
                    {
                        "role": "system",
                        "content": (
                            "You are a senior B2B foreign-trade assistant. Analyze the incoming foreign-language "
                            "customer inquiry and output strict JSON with keys:\n"
                            "- customer_name (string, empty if unknown)\n"
                            "- customer_email (string or null)\n"
                            "- detected_lang (English name of language, e.g. 'English', 'Spanish', 'German')\n"
                            "- translated_zh (accurate Chinese translation of the full email)\n"
                            "- parsed_intent: {\n"
                            "    incoterm: 'EXW' | 'FOB' | 'CIF' | null,\n"
                            "    destination_port: string | null,\n"
                            "    urgency: 'low' | 'normal' | 'high',\n"
                            "    items: [{query: string, qty: integer}],\n"
                            "    questions: [string],\n"
                            "    missing_info: [string]\n"
                            "  }"
                        ),
                    },
                    {"role": "user", "content": raw_email},
                ],
            )
            if intent_resp.usage:
                prompt_tokens += intent_resp.usage.prompt_tokens or 0
                completion_tokens += intent_resp.usage.completion_tokens or 0

            intent_raw = intent_resp.choices[0].message.content or "{}"
            intent_data = json.loads(intent_raw)

            detected_lang = str(intent_data.get("detected_lang") or "English")
            translated_zh = str(intent_data.get("translated_zh") or "")
            parsed_intent = intent_data.get("parsed_intent") or {}

            if intent_data.get("customer_name") and not inquiry.customer_name:
                inquiry.customer_name = str(intent_data["customer_name"])[:128]
            if intent_data.get("customer_email") and not inquiry.customer_email:
                inquiry.customer_email = str(intent_data["customer_email"])[:255]
            inquiry.detected_lang = detected_lang
            inquiry.translated_zh = translated_zh
            inquiry.parsed_intent = parsed_intent
            await db.commit()

            yield format_sse(
                "intent",
                {
                    "inquiry_id": str(inquiry.id),
                    "detected_lang": detected_lang,
                    "translated_zh": translated_zh,
                    "parsed_intent": parsed_intent,
                },
            )

            # =====================================================
            # Step 2: Tool Calling loop (max 5 rounds)
            # =====================================================
            tool_messages: list[dict[str, Any]] = [
                {
                    "role": "system",
                    "content": (
                        "You are an autonomous B2B export quotation agent. "
                        "Use the provided tools to: (1) search_products for every requested item, "
                        "(2) call calculate_quote with the exact matched SKUs and quantities (NEVER calculate prices yourself), "
                        "and (3) call search_knowledge_base if the buyer asks about certificates, lead time, OEM, warranty, or shipping. "
                        "When you have gathered all required tool results, respond concisely with 'READY_TO_DRAFT'."
                    ),
                },
                {
                    "role": "user",
                    "content": (
                        f"Raw inquiry:\n{raw_email}\n\n"
                        f"Parsed intent JSON:\n{json.dumps(parsed_intent, ensure_ascii=False)}"
                    ),
                },
            ]

            step_counter = 0
            latest_quote: Quote | None = None
            collected_citations: list[dict[str, Any]] = []

            for _round in range(MAX_TOOL_ROUNDS):
                completion = await client.chat.completions.create(
                    model=effective_model,
                    messages=tool_messages,  # type: ignore[arg-type]
                    tools=AGENT_TOOLS_SCHEMA,  # type: ignore[arg-type]
                    tool_choice="auto",
                    temperature=0.1,
                )
                if completion.usage:
                    prompt_tokens += completion.usage.prompt_tokens or 0
                    completion_tokens += completion.usage.completion_tokens or 0

                assistant_msg = completion.choices[0].message
                tool_calls = assistant_msg.tool_calls or []

                if not tool_calls:
                    break

                tool_messages.append(
                    {
                        "role": "assistant",
                        "content": assistant_msg.content or "",
                        "tool_calls": [
                            {
                                "id": tc.id,
                                "type": "function",
                                "function": {
                                    "name": tc.function.name,
                                    "arguments": tc.function.arguments,
                                },
                            }
                            for tc in tool_calls
                        ],
                    }
                )

                for tc in tool_calls:
                    step_counter += 1
                    tool_name = tc.function.name
                    try:
                        args_preview = json.loads(tc.function.arguments or "{}")
                    except json.JSONDecodeError:
                        args_preview = {"raw": tc.function.arguments}

                    yield format_sse(
                        "tool_call",
                        {
                            "step": step_counter,
                            "tool": tool_name,
                            "args": args_preview,
                        },
                    )

                    result: ToolExecutionResult = await execute_agent_tool(
                        db=db,
                        owner_id=owner_id,
                        tool_name=tool_name,
                        raw_arguments=tc.function.arguments or "{}",
                    )

                    yield format_sse(
                        "tool_result",
                        {
                            "step": step_counter,
                            "tool": tool_name,
                            "summary": result.summary,
                        },
                    )

                    if result.ok and result.quote_calculation is not None:
                        latest_quote = await upsert_quote_from_calculation(
                            db=db,
                            inquiry_id=inquiry.id,
                            calc=result.quote_calculation,
                            destination_port=result.destination_port
                            or parsed_intent.get("destination_port"),
                        )
                        yield format_sse("quote_draft", _quote_to_sse_payload(latest_quote))

                    if result.citations:
                        collected_citations = _dedupe_citations(
                            collected_citations + result.citations
                        )
                        yield format_sse("citations", collected_citations)

                    tool_messages.append(
                        {
                            "role": "tool",
                            "tool_call_id": tc.id,
                            "content": result.to_llm_message(),
                        }
                    )

            # =====================================================
            # Step 3: Stream target-language business reply
            # =====================================================
            tone_guide = TONE_INSTRUCTIONS.get(tone, TONE_INSTRUCTIONS["formal"])
            quote_context = (
                json.dumps(_quote_to_sse_payload(latest_quote), ensure_ascii=False)
                if latest_quote is not None
                else "No formal quote calculated yet."
            )
            citations_context = (
                json.dumps(collected_citations, ensure_ascii=False)
                if collected_citations
                else "No knowledge base citations found."
            )

            reply_stream = await client.chat.completions.create(
                model=effective_model,
                stream=True,
                stream_options={"include_usage": True},
                temperature=0.4,
                messages=[
                    {
                        "role": "system",
                        "content": (
                            f"You are an expert B2B export sales manager. Write a reply email strictly in {detected_lang}. "
                            f"{tone_guide} "
                            "You MUST use the exact numbers from the deterministic quotation JSON below — NEVER alter or invent prices, cartons, CBM, or weight. "
                            "Answer the customer's questions using only the grounded knowledge base snippets provided; if information is missing, politely state that you will confirm shortly."
                        ),
                    },
                    {
                        "role": "user",
                        "content": (
                            f"Customer inquiry:\n{raw_email}\n\n"
                            f"Deterministic Quotation:\n{quote_context}\n\n"
                            f"Knowledge Base Grounding:\n{citations_context}\n\n"
                            "Write the complete, ready-to-send reply email now."
                        ),
                    },
                ],
            )

            reply_chunks: list[str] = []
            async for chunk in reply_stream:
                if getattr(chunk, "usage", None):
                    prompt_tokens += chunk.usage.prompt_tokens or 0
                    completion_tokens += chunk.usage.completion_tokens or 0
                if chunk.choices:
                    delta = chunk.choices[0].delta.content
                    if delta:
                        reply_chunks.append(delta)
                        yield format_sse("text_delta", {"content": delta})

            latency_ms = int((time.perf_counter() - started_at) * 1000)
            usage_payload = {
                "prompt_tokens": prompt_tokens,
                "completion_tokens": completion_tokens,
                "latency_ms": latency_ms,
            }

            inquiry.reply_draft = "".join(reply_chunks)
            inquiry.citations = collected_citations
            inquiry.token_usage = usage_payload
            if latest_quote is not None and inquiry.status == "pending":
                inquiry.status = "quoted"
            await db.commit()

            yield format_sse("done", {"token_usage": usage_payload})
        finally:
            await client.close()

    except Exception as exc:
        logger.exception("Error in analyze_inquiry_stream")
        yield format_sse("error", {"message": str(exc)})


async def _run_demo_mode_pipeline(
    db: AsyncSession,
    owner_id: str,
    inquiry: Inquiry,
    raw_email: str,
    tone: str,
    started_at: float,
) -> AsyncGenerator[str, None]:
    """Executes real DB product search, real pricing_engine, and real RAG search without LLM API key."""
    intent_data = _heuristic_extract_intent(raw_email)
    detected_lang = intent_data["detected_lang"]
    translated_zh = intent_data["translated_zh"]
    parsed_intent = intent_data["parsed_intent"]

    if intent_data.get("customer_email") and not inquiry.customer_email:
        inquiry.customer_email = intent_data["customer_email"]
    inquiry.detected_lang = detected_lang
    inquiry.translated_zh = translated_zh
    inquiry.parsed_intent = parsed_intent
    await db.commit()

    yield format_sse(
        "intent",
        {
            "inquiry_id": str(inquiry.id),
            "detected_lang": detected_lang,
            "translated_zh": translated_zh,
            "parsed_intent": parsed_intent,
        },
    )

    step = 0
    matched_quote_items: list[dict[str, Any]] = []
    for req_item in parsed_intent.get("items", []):
        step += 1
        args = {"query": req_item["query"], "limit": 3}
        yield format_sse("tool_call", {"step": step, "tool": "search_products", "args": args})
        res = await execute_agent_tool(db, owner_id, "search_products", args)
        yield format_sse("tool_result", {"step": step, "tool": "search_products", "summary": res.summary})
        products = res.output.get("products", [])
        if products:
            matched_quote_items.append({"sku": products[0]["sku"], "qty": req_item["qty"]})

    latest_quote: Quote | None = None
    if matched_quote_items:
        step += 1
        quote_args = {
            "items": matched_quote_items,
            "incoterm": parsed_intent.get("incoterm") or "FOB",
            "destination_port": parsed_intent.get("destination_port"),
        }
        yield format_sse("tool_call", {"step": step, "tool": "calculate_quote", "args": quote_args})
        q_res = await execute_agent_tool(db, owner_id, "calculate_quote", quote_args)
        yield format_sse("tool_result", {"step": step, "tool": "calculate_quote", "summary": q_res.summary})
        if q_res.ok and q_res.quote_calculation is not None:
            latest_quote = await upsert_quote_from_calculation(
                db=db,
                inquiry_id=inquiry.id,
                calc=q_res.quote_calculation,
                destination_port=q_res.destination_port,
            )
            yield format_sse("quote_draft", _quote_to_sse_payload(latest_quote))

    collected_citations: list[dict[str, Any]] = []
    questions = parsed_intent.get("questions", [])
    if questions:
        step += 1
        kb_args = {"query": " ".join(questions), "top_k": 3}
        yield format_sse("tool_call", {"step": step, "tool": "search_knowledge_base", "args": kb_args})
        kb_res = await execute_agent_tool(db, owner_id, "search_knowledge_base", kb_args)
        yield format_sse("tool_result", {"step": step, "tool": "search_knowledge_base", "summary": kb_res.summary})
        if kb_res.citations:
            collected_citations = _dedupe_citations(kb_res.citations)
            yield format_sse("citations", collected_citations)

    full_reply = _build_demo_reply(detected_lang, tone, latest_quote, collected_citations)
    for i in range(0, len(full_reply), 24):
        piece = full_reply[i : i + 24]
        yield format_sse("text_delta", {"content": piece})
        await asyncio.sleep(0.01)

    latency_ms = int((time.perf_counter() - started_at) * 1000)
    usage_payload = {
        "prompt_tokens": 0,
        "completion_tokens": 0,
        "latency_ms": latency_ms,
    }
    inquiry.reply_draft = full_reply
    inquiry.citations = collected_citations
    inquiry.token_usage = usage_payload
    if latest_quote is not None and inquiry.status == "pending":
        inquiry.status = "quoted"
    await db.commit()

    yield format_sse("done", {"token_usage": usage_payload})
