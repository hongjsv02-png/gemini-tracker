(function () {
    'use strict';

    const sentQuestions = new Set();
    const sentResponses = new Set();
    const snapshots = new Map();

    let sessionConvId = 'new_' + Date.now();
    let lastPathname = location.pathname;

    setInterval(() => {
        if (location.pathname !== lastPathname) {
            lastPathname = location.pathname;
            if (location.pathname === '/app') {
                sessionConvId = 'new_' + Date.now();
            }
            snapshots.clear();
            // 대화로 돌아올 때 해당 대화의 sentQuestions 초기화 → 서버 재확인
            const parts = location.pathname.split('/');
            const convId = parts[parts.length - 1];
            if (convId && convId !== 'app') {
                for (const key of sentQuestions) {
                    if (key.endsWith(`|${convId}`)) sentQuestions.delete(key);
                }
            }
        }
    }, 500);

    function getConversationId() {
        const parts = location.pathname.split('/');
        const urlId = parts[parts.length - 1];
        return (urlId && urlId !== 'app') ? urlId : sessionConvId;
    }

    function getConversationTitle() {
        const activeLink = document.querySelector('a[data-test-id="conversation"][aria-current="true"]')
                        || document.querySelector('a[data-test-id="conversation"].selected');
        if (activeLink) {
            const firstLine = activeLink.innerText.split('\n')[0].trim();
            if (firstLine) return firstLine;
        }
        // 사이드바 셀렉터 실패 시 탭 제목에서 추출
        const raw = document.title;
        const cleaned = raw.replace(/\s*[-|]\s*Gemini\s*$/i, '').trim();
        return cleaned || null;
    }

    function findImageNear(el) {
        let cur = el;
        for (let i = 0; i < 8; i++) {
            cur = cur.parentElement;
            if (!cur) return null;
            const img = cur.querySelector('img[data-test-id="uploaded-img"]');
            if (img) return img;
        }
        return null;
    }

    function getImageBase64(imgEl) {
        return new Promise((resolve) => {
            if (!imgEl) return resolve(null);
            const capture = () => {
                try {
                    const canvas = document.createElement('canvas');
                    canvas.width = imgEl.naturalWidth || imgEl.width || 400;
                    canvas.height = imgEl.naturalHeight || imgEl.height || 300;
                    canvas.getContext('2d').drawImage(imgEl, 0, 0);
                    resolve(canvas.toDataURL('image/jpeg', 0.8));
                } catch (e) { resolve(null); }
            };
            if (imgEl.complete && imgEl.naturalWidth > 0) capture();
            else { imgEl.onload = capture; imgEl.onerror = () => resolve(null); }
        });
    }

    async function sendQuestion(text, imageBase64) {
        try {
            await fetch('http://localhost:5000/api/question', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    question: text,
                    image: imageBase64 || null,
                    conversation_id: getConversationId(),
                    conversation_title: getConversationTitle()
                })
            });
            console.log('[Gemini Tracker] 질문 저장됨:', text.slice(0, 30));
        } catch (e) {
            console.warn('[Gemini Tracker] 서버 연결 실패');
        }
    }

    async function sendResponse(questionText, responseText) {
        try {
            await fetch('http://localhost:5000/api/response', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    question: questionText,
                    response: responseText,
                    conversation_id: getConversationId(),
                    conversation_title: getConversationTitle()
                })
            });
            console.log('[Gemini Tracker] 답변 저장됨');
            return true;
        } catch (e) {
            console.warn('[Gemini Tracker] 서버 연결 실패');
            return false;
        }
    }

    async function scanQuestions() {
        // 새 대화 페이지면 URL이 확정될 때까지 추가 대기
        if (location.pathname === '/app') {
            await new Promise(r => setTimeout(r, 2000));
        }
        const els = document.querySelectorAll('.query-text-line');
        for (const el of els) {
            const text = el.textContent.trim();
            const convId = getConversationId();
            const key = `${text}|${convId}`;
            if (!text || sentQuestions.has(key)) continue;
            sentQuestions.add(key);
            const imgEl = findImageNear(el);
            const imageBase64 = await getImageBase64(imgEl);
            sendQuestion(text, imageBase64);
        }
    }

    const observer = new MutationObserver(() => setTimeout(scanQuestions, 2000));
    observer.observe(document.body, { childList: true, subtree: true });

    setInterval(async () => {
        const els = document.querySelectorAll('.markdown.markdown-main-panel');
        for (let idx = 0; idx < els.length; idx++) {
            const text = els[idx].innerText.trim();
            if (!text) continue;

            const prev = snapshots.get(idx);
            if (prev === text) {
                if (!sentResponses.has(text)) {
                    const questions = [...document.querySelectorAll('.query-text-line')];
                    const questionText = questions[idx] ? questions[idx].textContent.trim() : '';
                    const ok = await sendResponse(questionText, text);
                    if (ok) sentResponses.add(text);
                }
            } else {
                snapshots.set(idx, text);
            }
        }
    }, 5000);

    console.log('[Gemini Tracker] 시작됨 v1.2');
})();
