from __future__ import annotations

from app.graph.state import AgentState
from app.services.llm import get_llm_provider
from app.services.image import get_image_provider


async def extract_visuals(state: AgentState) -> dict:
    llm = get_llm_provider()
    points = await llm.extract_visuals(state["article_content"])
    return {"visual_points": points, "status": "visuals_extracted"}


async def generate_images(state: AgentState) -> dict:
    image_provider = get_image_provider()
    urls = await image_provider.generate_images(state["visual_points"])
    return {"image_urls": urls, "status": "completed"}
