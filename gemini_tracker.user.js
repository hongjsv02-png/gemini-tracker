// ==UserScript==
// @name         Gemini 질문 수집기
// @namespace    http://tampermonkey.net/
// @version      3.0
// @description  Gemini 질문 + 답변을 자동으로 저장합니다
// @author       Me
// @match        https://gemini.google.com/*
// @grant        GM_xmlhttpRequest
// @connect      localhost
// ==/UserScript==

(function () {
    'use strict';

    const SERVER = 'http://localhost:5000/api/question';
    const sentQuestions = new Set();
    const sentResponses = new Set();

    function getConversationId() {
        const parts = window.location.pathname.split('/');
        const id = parts[parts.length - 1];
        return (id && id !== 'app') ? id : 'new';
    }

    function getConversationTitle() {
        // Gemini 탭 제목: "대화 주제 - Gemini" 형식
        const raw = document.title;
        const cleaned = raw.replace(/\s*[-|]\s*Gemini\s*$/i, '').trim();
        return cleaned || '새 대화';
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
        GM_xmlhttpRequest({
            method: 'POST',
            url: SERVER,
            headers: { 'Content-Type': 'application/json' },
            data: JSON.stringify({
                question: text,
                image: imageBase64 || null,
                conversation_id: getConversationId(),
                conversation_title: getConversationTitle()
            }),
            onload: () => console.log('[Gemini Tracker] 질문 저장됨:', text.slice(0, 30)),
            onerror: () => console.warn('[Gemini Tracker] 서버 연결 실패')
        });
    }

    function sendResponse(questionText, responseText) {
        GM_xmlhttpRequest({
            method: 'POST',
            url: 'http://localhost:5000/api/response',
            headers: { 'Content-Type': 'application/json' },
            data: JSON.stringify({
                question: questionText,
                response: responseText,
                conversation_id: getConversationId(),
                conversation_title: getConversationTitle()
            }),
            onload: () => console.log('[Gemini Tracker] 답변 저장됨'),
            onerror: () => console.warn('[Gemini Tracker] 서버 연결 실패')
        });
    }

    async function scanQuestions() {
        const els = document.querySelectorAll('.query-text-line');
        for (const el of els) {
            const text = el.textContent.trim();
            if (!text || sentQuestions.has(text)) continue;
            sentQuestions.add(text);
            const imgEl = findImageNear(el);
            const imageBase64 = await getImageBase64(imgEl);
            sendQuestion(text, imageBase64);
        }
    }

    const observer = new MutationObserver(() => setTimeout(scanQuestions, 300));
    observer.observe(document.body, { childList: true, subtree: true });

    // 답변은 5초마다 스냅샷 비교로 안정화 감지
    const snapshots = new Map();

    setInterval(() => {
        document.querySelectorAll('.markdown.markdown-main-panel').forEach((el, idx) => {
            const text = el.innerText.trim();
            if (!text) return;

            const prev = snapshots.get(idx);
            if (prev === text) {
                // 5초 전이랑 같으면 스트리밍 완료
                if (!sentResponses.has(text)) {
                    sentResponses.add(text);
                    const questions = [...document.querySelectorAll('.query-text-line')];
                    const questionText = questions[idx] ? questions[idx].textContent.trim() : '';
                    console.log('[Gemini Tracker] 답변 안정화 확인, 전송:', text.slice(0, 40));
                    sendResponse(questionText, text);
                }
            } else {
                snapshots.set(idx, text);
            }
        });
    }, 5000);

    console.log('[Gemini Tracker] 시작됨 v3 - 질문 + 답변 감지');
})();
