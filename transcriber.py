from faster_whisper import WhisperModel

_model_cache: dict[str, WhisperModel] = {}


def _get_model(model_size: str, device: str = "cpu") -> WhisperModel:
    key = f"{model_size}_{device}"
    if key not in _model_cache:
        print(f"Whisper 모델 로딩 중: {model_size} ({device})")
        _model_cache[key] = WhisperModel(model_size, device=device, compute_type="int8")
    return _model_cache[key]


def transcribe(audio_path: str, model_size: str = "small", language: str = "ko") -> str:
    model = _get_model(model_size)
    segments, info = model.transcribe(audio_path, language=language, beam_size=5)
    print(f"감지 언어: {info.language} (확률: {info.language_probability:.2f})")

    text_parts = []
    for segment in segments:
        text_parts.append(segment.text.strip())
        print(f"  [{segment.start:.1f}s → {segment.end:.1f}s] {segment.text.strip()}")

    return "\n".join(text_parts)
