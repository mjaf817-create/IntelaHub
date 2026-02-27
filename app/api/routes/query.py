import asyncio
import json

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import StreamingResponse

from app.core.config import get_settings
from app.core.logging import logger
from app.core.security import limiter
from app.models.query import QueryFilters, QueryRequest, QueryResponse
from app.services import (
    cache_service,
    memory_service,
    personalization_service,
    reranking_service,
    retrieval_service,
)
from app.services import llm_service
from app.utils.filters import analyze_query

router = APIRouter()


def _apply_explicit_overrides(filters: QueryFilters, overrides: QueryFilters | None) -> QueryFilters:
    """Apply any filter values explicitly set in the request body on top of LLM-extracted ones."""
    if not overrides:
        return filters
    if overrides.genre:
        filters.genre = overrides.genre
    if overrides.min_year is not None:
        filters.min_year = overrides.min_year
    if overrides.max_year is not None:
        filters.max_year = overrides.max_year
    if overrides.min_rating is not None:
        filters.min_rating = overrides.min_rating
    return filters


@router.post("/query", response_model=QueryResponse)
@limiter.limit(f"{get_settings().rate_limit_requests}/minute")
async def query_movies(request: Request, body: QueryRequest):
    # 1. Session: get or create in-memory session for conversation continuity
    session_id, memory = memory_service.get_or_create_session(body.session_id)

    # 2. Unified LLM analysis: safety check + filter extraction + follow-up detection — one call
    previous_query = memory.history[-1]["query"] if memory.history else ""
    analysis = analyze_query(body.query, previous_query)
    if not analysis.safe:
        raise HTTPException(status_code=400, detail="Query rejected: potentially unsafe content detected.")

    # 3. Filters: start from LLM analysis, apply any explicit UI overrides on top
    filters = QueryFilters(
        genre=analysis.genre,
        min_year=analysis.min_year,
        max_year=analysis.max_year,
        min_rating=analysis.min_rating,
    )
    filters = _apply_explicit_overrides(filters, body.filters)

    # 4. Memory: semantic follow-up resolution (LLM-guided; falls back to keywords)
    resolved_filters = memory.resolve_query(body.query, filters, analysis)

    # 5. Cache: return immediately if this exact query+filters was seen before
    key = cache_service.cache_key("query", body.query, resolved_filters.model_dump())
    cached = cache_service.get_query_result(key)
    if cached:
        logger.info(f"Cache hit: {body.query[:50]}")
        return QueryResponse(**{**cached, "session_id": session_id})

    # 6. Pipeline: retrieve → personalize → rerank
    results = retrieval_service.hybrid_retrieve(body.query, resolved_filters)
    results = personalization_service.apply_personalization(results, body.preferences)
    results = reranking_service.rerank(results, query=body.query)

    # 7. Memory: record this turn so the next query can reference it
    memory.add_turn(body.query, resolved_filters)
    memory_service.save_session(session_id, memory)

    filters_applied = {k: v for k, v in resolved_filters.model_dump().items() if v is not None}
    response = QueryResponse(
        query=body.query,
        filters_applied=filters_applied,
        results=results,
        session_id=session_id,
    )

    cache_service.set_query_result(key, response.model_dump())
    return response


@router.post("/query/stream")
@limiter.limit(f"{get_settings().rate_limit_requests}/minute")
async def stream_query(request: Request, body: QueryRequest):
    # 1. Session
    session_id, memory = memory_service.get_or_create_session(body.session_id)

    # 2. Unified LLM analysis (same as /query)
    previous_query = memory.history[-1]["query"] if memory.history else ""
    analysis = analyze_query(body.query, previous_query)
    if not analysis.safe:
        raise HTTPException(status_code=400, detail="Query rejected: potentially unsafe content detected.")

    # 3. Filters
    filters = QueryFilters(
        genre=analysis.genre,
        min_year=analysis.min_year,
        max_year=analysis.max_year,
        min_rating=analysis.min_rating,
    )
    filters = _apply_explicit_overrides(filters, body.filters)

    # 4. Memory resolution
    resolved_filters = memory.resolve_query(body.query, filters, analysis)

    # 5 & 6. Pipeline: retrieve → personalize → rerank
    results = retrieval_service.hybrid_retrieve(body.query, resolved_filters)
    results = personalization_service.apply_personalization(results, body.preferences)
    results = reranking_service.rerank(results, query=body.query)

    # Snapshot history before appending so the LLM gets prior context only
    prior_history = memory.history[:]
    memory.add_turn(body.query, resolved_filters)
    memory_service.save_session(session_id, memory)

    filters_applied = {k: v for k, v in resolved_filters.model_dump().items() if v is not None}

    # 7. Stream: metadata first → LLM tokens → done
    async def event_stream():
        yield f"data: {json.dumps({'event': 'metadata', 'query': body.query, 'session_id': session_id, 'filters_applied': filters_applied, 'results': [r.model_dump() for r in results]})}\n\n"

        async for token in llm_service.stream_recommendation(body.query, results, prior_history):
            yield f"data: {json.dumps({'event': 'token', 'text': token})}\n\n"
            await asyncio.sleep(0)

        yield f"data: {json.dumps({'event': 'done'})}\n\n"

    return StreamingResponse(event_stream(), media_type="text/event-stream")
