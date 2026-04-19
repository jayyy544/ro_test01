def generate_api_stub_response(request_id: str, speech_text: str, recent_action: str) -> dict:
    text = speech_text.replace(' ', '').strip()

    base = {
        'request_id': request_id,
        'status': 'ok',
        'intent': 'api_stub',
        'reply_text': '',
        'robot_action': 'NONE',
        'need_action': False,
        'source': 'api_stub'
    }

    if not text and recent_action == 'WAVE':
        base.update({
            'intent': 'wave_detected',
            'reply_text': '【API_STUB】你好，我通过预留接口识别到你在挥手。',
            'robot_action': 'WAVE_BACK',
            'need_action': True
        })
        return base

    if '你好' in text or '您好' in text or text.lower() in ['hi', 'hello']:
        base.update({
            'intent': 'greeting',
            'reply_text': '【API_STUB】你好，这是预留给后续大模型或云端接口的位置。'
        })
        return base

    if '你是谁' in text or '你叫什么' in text:
        base.update({
            'intent': 'identity',
            'reply_text': '【API_STUB】我是一个视听交互机器人，目前这里还是接口占位版本。'
        })
        return base

    base.update({
        'intent': 'fallback',
        'reply_text': '【API_STUB】我收到了你的输入，后续这里可以替换成真实语义 API。'
    })
    return base
