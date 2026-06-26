import os
import google.generativeai as genai


def summarize(transcript: str, api_key: str, language: str = "ko") -> str:
    genai.configure(api_key=api_key)
    model = genai.GenerativeModel("gemini-1.5-flash")

    lang_instruction = "한국어로" if language == "ko" else "in English"
    prompt = f"""다음은 음성 녹음의 텍스트 변환본입니다.
{lang_instruction} 핵심 내용을 간결하게 요약해주세요.
- 주요 주제와 핵심 포인트를 bullet point로 정리
- 중요한 결정사항이나 액션 아이템이 있으면 별도로 표시
- 전체 분량의 20~30% 수준으로 요약

[원본 텍스트]
{transcript}

[요약]"""

    response = model.generate_content(prompt)
    return response.text
