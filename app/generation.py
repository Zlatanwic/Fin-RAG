from __future__ import annotations

from app.schemas import Source
from config import settings


def generate_answer(query: str, final_sources: list[Source]) -> str:
    if not final_sources:
        return "抱歉，知识库中没有找到相关信息。"

    if not settings.llm_api_key:
        preview = final_sources[0].text[:500]
        return (
            "LLM 未配置，当前返回检索片段预览。请设置 LLM_API_KEY 后再启用生成回答。\n\n"
            f"来源：{final_sources[0].doc_name}\n{preview}..."
        )

    context_str = "\n\n".join(
        f"--- 文档 {index + 1}: {source.doc_name} ---\n{source.text}"
        for index, source in enumerate(final_sources)
    )
    system_prompt = (
        "你是专业的金融分析助手。请严格基于提供的文档内容回答。\n"
        "要求：\n"
        "1. 回答要结构化、简洁、客观。\n"
        "2. 如果文档中没有答案，直接说明没有找到相关信息。\n"
        "3. 不要编造文档之外的事实。"
    )
    user_prompt = f"用户问题：{query}\n\n参考文档：\n{context_str}"

    try:
        import openai

        client = openai.OpenAI(api_key=settings.llm_api_key, base_url=settings.llm_base_url)
        response = client.chat.completions.create(
            model=settings.llm_model_name,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            stream=False,
            temperature=0.3,
        )
        return response.choices[0].message.content or "LLM 返回了空内容。"
    except Exception as exc:
        preview = final_sources[0].text[:500]
        return f"LLM 生成失败：{exc}\n\n来源：{final_sources[0].doc_name}\n{preview}..."
