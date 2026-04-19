def generate_dialogue_response(request_id: str, speech_text: str, recent_action: str) -> dict:
    text = speech_text.replace(' ', '').strip()

    base = {
        'request_id': request_id,
        'status': 'ok',
        'intent': 'fallback',
        'reply_text': '',
        'robot_action': 'NONE',
        'need_action': False
    }

    # 1. 打招呼
    if '你好' in text or '您好' in text or text.lower() in ['hi', 'hello']:
        if recent_action == 'WAVE':
            base.update({
                'intent': 'greeting',
                'reply_text': '你好，我看到你在挥手，很高兴和你交流。',
                'robot_action': 'WAVE_BACK',
                'need_action': True
            })
        else:
            base.update({
                'intent': 'greeting',
                'reply_text': '你好，很高兴和你交流。'
            })
        return base

    # 2. 机器人身份
    if '你是谁' in text or '你叫什么' in text:
        if recent_action == 'WAVE':
            base.update({
                'intent': 'identity',
                'reply_text': '我是一个视听交互机器人，我也看到了你的挥手。'
            })
        else:
            base.update({
                'intent': 'identity',
                'reply_text': '我是一个视听交互机器人，可以通过语音和动作与你交互。'
            })
        return base

    # 3. 只有动作
    if recent_action == 'WAVE':
        base.update({
            'intent': 'wave_detected',
            'reply_text': '你好，我看到你在挥手。',
            'robot_action': 'WAVE_BACK',
            'need_action': True
        })
        return base

    # 4. 兜底
    base.update({
        'intent': 'fallback',
        'reply_text': '我收到了你的输入，但目前还是规则版语义节点。'
    })
    return base
