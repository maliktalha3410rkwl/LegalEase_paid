// LegalEase PK - Interactive Chatbot Engine

document.addEventListener('DOMContentLoaded', function () {
    const chatForm = document.getElementById('chat-form');
    const messageInput = document.getElementById('chat-message-input');
    const messagesContainer = document.getElementById('chat-messages');
    const newChatBtn = document.getElementById('btn-new-chat');
    const csrfToken = document.querySelector('meta[name="csrf-token"]')?.getAttribute('content');

    let activeConversationId = document.getElementById('active-conversation-id')?.value || null;
    const currentLang = document.documentElement.getAttribute('lang') || 'en';

    function scrollToBottom() {
        if (messagesContainer) {
            messagesContainer.scrollTop = messagesContainer.scrollHeight;
        }
    }

    scrollToBottom();

    // Enter to submit (Shift+Enter for newline)
    if (messageInput) {
        messageInput.addEventListener('keydown', function (e) {
            if (e.key === 'Enter' && !e.shiftKey) {
                e.preventDefault();
                if (chatForm) {
                    chatForm.dispatchEvent(new Event('submit', { cancelable: true }));
                }
            }
        });
    }

    // New conversation trigger
    if (newChatBtn) {
        newChatBtn.addEventListener('click', async function () {
            try {
                const response = await fetch('/chatbot/new', {
                    method: 'POST',
                    headers: {
                        'Content-Type': 'application/json',
                        'X-CSRFToken': csrfToken
                    }
                });
                const data = await response.json();
                if (data.success) {
                    window.location.href = `/chatbot/?c=${data.conversation_id}`;
                }
            } catch (err) {
                console.error('Failed to create new conversation:', err);
            }
        });
    }

    // Chat form submit
    if (chatForm) {
        chatForm.addEventListener('submit', async function (e) {
            e.preventDefault();
            const text = messageInput.value.trim();
            if (!text) return;

            // Render User Bubble
            const userBubble = document.createElement('div');
            userBubble.className = 'chat-bubble chat-bubble-user';
            userBubble.innerHTML = `<div>${escapeHtml(text)}</div><div class="chat-timestamp text-end">Just now</div>`;
            messagesContainer.appendChild(userBubble);

            messageInput.value = '';
            scrollToBottom();

            // Render Loading Spinner
            const loadingBubble = document.createElement('div');
            loadingBubble.className = 'chat-bubble chat-bubble-assistant loading-bubble';
            const thinkingText = currentLang === 'ur' ? 'جواب تیار ہو رہا ہے' : 'Thinking';
            loadingBubble.setAttribute('role', 'status');
            loadingBubble.setAttribute('aria-live', 'polite');
            loadingBubble.innerHTML = `
                <div class="typing-indicator" aria-label="${thinkingText}">
                    <span class="typing-dot"></span><span class="typing-dot"></span><span class="typing-dot"></span>
                    <span class="visually-hidden">${thinkingText}</span>
                </div>
            `;
            messagesContainer.appendChild(loadingBubble);
            scrollToBottom();

            try {
                const response = await fetch('/chatbot/message', {
                    method: 'POST',
                    headers: {
                        'Content-Type': 'application/json',
                        'X-CSRFToken': csrfToken
                    },
                    body: JSON.stringify({
                        message: text,
                        conversation_id: activeConversationId,
                        language: currentLang
                    })
                });

                const data = await response.json();
                loadingBubble.remove();

                if (response.ok && data.success) {
                    if (data.conversation_id && !activeConversationId) {
                        activeConversationId = data.conversation_id;
                    }

                    const asstBubble = document.createElement('div');
                    asstBubble.className = 'chat-bubble chat-bubble-assistant';
                    
                    // Simple markdown-to-html line parsing for clean display
                    const formattedContent = formatMarkdown(data.reply);
                    asstBubble.innerHTML = `
                        <div class="fw-bold text-navy mb-1 small">LegalEase PK Assistant</div>
                        <div>${formattedContent}</div>
                        <div class="chat-timestamp text-muted small mt-2">${data.timestamp || 'Just now'}</div>
                    `;
                    messagesContainer.appendChild(asstBubble);
                } else {
                    const errorBubble = document.createElement('div');
                    errorBubble.className = 'chat-bubble chat-bubble-assistant text-danger';
                    const upgradeBtn = data.limit_reached && data.upgrade_url
                        ? `<div class="mt-2"><a href="${escapeHtml(data.upgrade_url)}" class="btn btn-sm btn-gold fw-semibold">Upgrade to Pro</a></div>`
                        : '';
                    errorBubble.innerHTML = `<div><i class="bi bi-exclamation-triangle me-1" aria-hidden="true"></i> ${escapeHtml(data.error || 'I could not answer that just now. Please try again in a moment.')}</div>${upgradeBtn}`;
                    messagesContainer.appendChild(errorBubble);
                }
            } catch (err) {
                loadingBubble.remove();
                const errorBubble = document.createElement('div');
                errorBubble.className = 'chat-bubble chat-bubble-assistant text-danger';
                errorBubble.innerHTML = `<div><i class="bi bi-wifi-off me-1" aria-hidden="true"></i> Looks like the connection dropped. Check your internet and send it again.</div>`;
                messagesContainer.appendChild(errorBubble);
            }

            scrollToBottom();
        });
    }

    function escapeHtml(text) {
        const div = document.createElement('div');
        div.textContent = text;
        return div.innerHTML;
    }

    // Assistant Markdown -> escaped HTML (headings, bold, bullets, tables).
    function formatMarkdown(text) {
        if (!text) return '';
        if (window.LEDocs) return window.LEDocs.markdownToSafeHtml(text);
        return escapeHtml(text);
    }
});
