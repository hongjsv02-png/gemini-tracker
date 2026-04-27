from flask import Flask, request, jsonify, render_template_string
import json, os, base64
from datetime import datetime
from collections import defaultdict

app = Flask(__name__)
BASE_DIR = os.path.dirname(__file__)

@app.before_request
def handle_preflight():
    if request.method == 'OPTIONS':
        res = app.make_response('')
        res.headers['Access-Control-Allow-Origin'] = '*'
        res.headers['Access-Control-Allow-Methods'] = 'GET, POST, OPTIONS'
        res.headers['Access-Control-Allow-Headers'] = 'Content-Type'
        return res

@app.after_request
def add_cors(response):
    response.headers['Access-Control-Allow-Origin'] = '*'
    response.headers['Access-Control-Allow-Methods'] = 'GET, POST, OPTIONS'
    response.headers['Access-Control-Allow-Headers'] = 'Content-Type'
    return response
QUESTIONS_FILE = os.path.join(BASE_DIR, 'questions.json')
IMAGES_DIR = os.path.join(BASE_DIR, 'images')
os.makedirs(IMAGES_DIR, exist_ok=True)

def load_questions():
    if os.path.exists(QUESTIONS_FILE):
        with open(QUESTIONS_FILE, 'r', encoding='utf-8') as f:
            return json.load(f)
    return []

def save_questions(questions):
    with open(QUESTIONS_FILE, 'w', encoding='utf-8') as f:
        json.dump(questions, f, ensure_ascii=False, indent=2)

HTML = """
<!DOCTYPE html>
<html lang="ko">
<head>
  <meta charset="UTF-8">
  <title>Gemini 질문 기록</title>
  <style>
    * { box-sizing: border-box; }
    body { font-family: sans-serif; max-width: 900px; margin: 40px auto; padding: 0 20px; background: #f5f5f5; }
    h1 { color: #333; }
    .summary { color: #666; margin-bottom: 24px; }
    .section { background: white; border-radius: 12px; margin-bottom: 16px; box-shadow: 0 1px 4px rgba(0,0,0,0.1); overflow: hidden; }
    .section-header { padding: 14px 20px; background: #f0f4ff; cursor: pointer; display: flex; justify-content: space-between; align-items: center; }
    .section-header:hover { background: #e8eeff; }
    .section-title { font-weight: bold; color: #3a3a8c; }
    .section-meta { font-size: 12px; color: #888; }
    .card { padding: 16px 20px; border-bottom: 1px solid #f0f0f0; }
    .card:last-child { border-bottom: none; }
    .card-top { display: flex; gap: 14px; align-items: flex-start; }
    .card img { max-width: 120px; max-height: 120px; border-radius: 6px; border: 1px solid #eee; object-fit: cover; flex-shrink: 0; }
    .q-text { font-size: 15px; font-weight: bold; color: #222; margin-bottom: 4px; }
    .meta { font-size: 11px; color: #bbb; margin-bottom: 10px; }

    .answer-section { margin-top: 12px; }
    .my-answer-box { background: #f0f8ff; border-radius: 8px; padding: 12px; margin-bottom: 10px; }
    .my-answer-box label { font-size: 12px; font-weight: bold; color: #2255aa; display: block; margin-bottom: 6px; }
    .my-answer-box textarea { width: 100%; border: 1px solid #cce0ff; border-radius: 6px; padding: 8px; font-size: 14px; resize: vertical; min-height: 80px; }
    .my-answer-box button { margin-top: 8px; background: #2255aa; color: white; border: none; padding: 8px 20px; border-radius: 6px; cursor: pointer; font-size: 14px; }
    .my-answer-box button:hover { background: #1a4488; }

    .gemini-answer { background: #f9fff0; border-radius: 8px; padding: 12px; border: 1px solid #c8e6c9; }
    .gemini-answer label { font-size: 12px; font-weight: bold; color: #2e7d32; display: block; margin-bottom: 6px; }
    .gemini-answer .text { font-size: 14px; color: #333; white-space: pre-wrap; max-height: 200px; overflow-y: auto; }
    .hidden-answer { text-align: center; padding: 10px; }
    .reveal-btn { background: #ff9800; color: white; border: none; padding: 8px 20px; border-radius: 6px; cursor: pointer; font-size: 14px; }
    .reveal-btn:hover { background: #f57c00; }

    .submitted-answer { background: #e8f5e9; border-radius: 8px; padding: 10px 12px; margin-bottom: 10px; }
    .submitted-answer label { font-size: 12px; font-weight: bold; color: #388e3c; display: block; margin-bottom: 4px; }
    .submitted-answer .text { font-size: 14px; color: #333; }

    .collapsed .section-body { display: none; }
    .empty { color: #aaa; text-align: center; margin-top: 60px; }
  </style>
</head>
<body>
  <h1>Gemini 질문 기록</h1>
  <p class="summary">총 {{ total }}개 질문 · {{ conv_count }}개 대화</p>

  {% if conversations %}
    {% for conv_id, items in conversations.items() %}
    <div class="section">
      <div class="section-header" onclick="this.closest('.section').classList.toggle('collapsed')">
        <span class="section-title">💬 {{ items[-1].get('conversation_title') or conv_id[:16] }}</span>
        <span class="section-meta">{{ items|length }}개 질문 · {{ items[0].time }}</span>
      </div>
      <div class="section-body">
        {% for q in items %}
        <div class="card" id="card-{{ q.id }}">
          <div class="card-top">
            {% if q.image %}
            <img src="/image/{{ q.id }}" alt="첨부 이미지">
            {% endif %}
            <div style="flex:1">
              <div class="q-text">{{ q.question }}</div>
              <div class="meta">#{{ q.id }} · {{ q.time }}</div>
            </div>
          </div>

          <div class="answer-section">
            {% if q.my_answer %}
              <div class="submitted-answer">
                <label>내 답변</label>
                <div class="text">{{ q.my_answer }}</div>
              </div>
              {% if q.gemini_answer %}
              <div class="gemini-answer">
                <label>Gemini 답변</label>
                <div class="text">{{ q.gemini_answer }}</div>
              </div>
              {% endif %}
            {% else %}
              {% if q.gemini_answer %}
              <div class="my-answer-box">
                <label>내 답변 먼저 써보기</label>
                <textarea id="ans-{{ q.id }}" placeholder="Gemini 답변 보기 전에 직접 풀어보세요..."></textarea>
                <button onclick="submitAnswer({{ q.id }})">제출하고 답변 보기</button>
              </div>
              {% else %}
              <div style="color:#aaa;font-size:13px;padding:4px 0;">Gemini 답변 수집 중...</div>
              {% endif %}
            {% endif %}
          </div>
        </div>
        {% endfor %}
      </div>
    </div>
    {% endfor %}
  {% else %}
    <p class="empty">아직 질문이 없어요. Gemini에서 질문해보세요!</p>
  {% endif %}

  <script>
    async function submitAnswer(id) {
      const text = document.getElementById('ans-' + id).value.trim();
      if (!text) { alert('답변을 입력해주세요!'); return; }
      const res = await fetch('/api/my_answer', {
        method: 'POST',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({id, my_answer: text})
      });
      if (res.ok) location.reload();
    }
    // 10초마다 자동 새로고침 (답변 수집 반영)
    setTimeout(() => location.reload(), 10000);
  </script>
</body>
</html>
"""

@app.route('/')
def index():
    questions = load_questions()
    conversations = defaultdict(list)
    for q in questions:
        conversations[q.get('conversation_id', 'unknown')].append(q)
    # 최신 대화가 위로 오도록 정렬
    sorted_convs = dict(sorted(conversations.items(),
        key=lambda x: x[1][-1]['time'], reverse=True))
    return render_template_string(HTML,
        conversations=sorted_convs,
        total=len(questions),
        conv_count=len(conversations))

@app.route('/image/<int:qid>')
def get_image(qid):
    path = os.path.join(IMAGES_DIR, f'{qid}.jpg')
    if os.path.exists(path):
        with open(path, 'rb') as f:
            return f.read(), 200, {'Content-Type': 'image/jpeg'}
    return '', 404

@app.route('/api/question', methods=['POST'])
def add_question():
    data = request.get_json()
    if not data or not data.get('question', '').strip():
        return jsonify({'status': 'error'}), 400

    question = data['question'].strip()
    image_b64 = data.get('image')
    conversation_id = data.get('conversation_id', 'unknown')

    questions = load_questions()
    if any(q['question'] == question and q.get('conversation_id') == conversation_id for q in questions):
        return jsonify({'status': 'duplicate'})

    qid = len(questions) + 1
    image_path = None

    if image_b64 and image_b64.startswith('data:image'):
        try:
            _, encoded = image_b64.split(',', 1)
            img_file = os.path.join(IMAGES_DIR, f'{qid}.jpg')
            with open(img_file, 'wb') as f:
                f.write(base64.b64decode(encoded))
            image_path = img_file
        except Exception as e:
            print(f'[이미지 저장 실패] {e}')

    conversation_title = data.get('conversation_title', '').strip() or conversation_id[:16]

    questions.append({
        'id': qid,
        'question': question,
        'image': image_path,
        'gemini_answer': None,
        'my_answer': None,
        'conversation_id': conversation_id,
        'conversation_title': conversation_title,
        'time': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    })
    save_questions(questions)
    print(f'[질문 저장] [{conversation_id[:8]}] {question[:50]}')
    return jsonify({'status': 'ok', 'id': qid})

@app.route('/api/response', methods=['POST'])
def add_response():
    data = request.get_json()
    if not data or not data.get('response', '').strip():
        return jsonify({'status': 'error'}), 400

    question_text = data.get('question', '').strip()
    response_text = data['response'].strip()

    conversation_title = data.get('conversation_title', '').strip()

    questions = load_questions()
    for q in reversed(questions):
        if q['question'] == question_text or not question_text:
            if not q['gemini_answer']:
                q['gemini_answer'] = response_text
                if conversation_title:
                    q['conversation_title'] = conversation_title
                save_questions(questions)
                print(f'[답변 저장] 질문: {question_text[:30]}')
                return jsonify({'status': 'ok'})
    return jsonify({'status': 'not_found'}), 404

@app.route('/api/my_answer', methods=['POST'])
def add_my_answer():
    data = request.get_json()
    qid = data.get('id')
    my_answer = data.get('my_answer', '').strip()
    if not qid or not my_answer:
        return jsonify({'status': 'error'}), 400

    questions = load_questions()
    for q in questions:
        if q['id'] == qid:
            q['my_answer'] = my_answer
            save_questions(questions)
            print(f'[내 답변 저장] id={qid}')
            return jsonify({'status': 'ok'})
    return jsonify({'status': 'not_found'}), 404

@app.route('/api/questions', methods=['GET'])
def get_questions():
    return jsonify(load_questions())

if __name__ == '__main__':
    print('서버 시작: http://localhost:5000')
    app.run(port=5000, debug=False)
