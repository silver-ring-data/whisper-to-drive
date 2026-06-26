from google import genai

_LEVEL = {
    "간결": "3~5줄 이내로 핵심만 요약",
    "보통": "전체 분량의 20~30% 수준으로 요약",
    "상세": "전체 분량의 40~50% 수준으로, 세부 내용까지 포함하여 요약",
}


def summarize(
    transcript: str,
    api_key: str,
    language: str = "ko",
    topic: str = "",
    level: str = "보통",
) -> str:
    client = genai.Client(api_key=api_key)

    lang = "한국어로" if language == "ko" else "in English"
    level_text = _LEVEL.get(level, _LEVEL["보통"])

    if topic.strip():
        context = f"다음은 '{topic.strip()}'에 관한 음성 녹음의 텍스트 변환본입니다.\n이 맥락을 고려하여 {lang} 핵심 내용을 요약해주세요."
    else:
        context = f"다음은 음성 녹음의 텍스트 변환본입니다.\n{lang} 핵심 내용을 요약해주세요."

    prompt = f"""{context}

요약 수준: {level_text}
- 주요 주제와 핵심 포인트를 bullet point로 정리
- 중요한 결정사항이나 액션 아이템이 있으면 별도로 표시

[원본 텍스트]
{transcript}

[요약]"""

    response = client.models.generate_content(model="gemini-2.5-flash", contents=prompt)
    return response.text
