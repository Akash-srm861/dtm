/**
 * app.js — BenefitsFinder Enhanced
 * Professional parallax effects and smooth animations
 */

document.addEventListener('DOMContentLoaded', () => {

    // ── Parallax Scroll Effect for Hero Orbs ──────────────────────────────
    const hero = document.querySelector('.hero');
    const orbs = document.querySelectorAll('.orb');
    
    if (hero && orbs.length > 0) {
        window.addEventListener('scroll', () => {
            const scrolled = window.pageYOffset;
            const heroHeight = hero.offsetHeight;
            
            // Only apply parallax when hero is visible
            if (scrolled < heroHeight) {
                orbs.forEach((orb, index) => {
                    const speed = 0.3 + (index * 0.1); // Different speeds for each orb
                    const yPos = scrolled * speed;
                    orb.style.transform = `translate(0, ${yPos}px)`;
                });
            }
        });
    }

    // ── Navbar Scroll Effect (sticky with shadow) ─────────────────────────
    const navbar = document.querySelector('.navbar');
    if (navbar) {
        window.addEventListener('scroll', () => {
            if (window.scrollY > 50) {
                navbar.classList.add('scrolled');
            } else {
                navbar.classList.remove('scrolled');
            }
        });
    }

    // ── Scroll Reveal Animation for Elements ──────────────────────────────
    const revealElements = document.querySelectorAll('.form-card, .how-it-works, .summary-stat');
    
    if ('IntersectionObserver' in window && revealElements.length > 0) {
        const revealObserver = new IntersectionObserver((entries) => {
            entries.forEach(entry => {
                if (entry.isIntersecting) {
                    entry.target.classList.add('reveal', 'active');
                    revealObserver.unobserve(entry.target);
                }
            });
        }, {
            threshold: 0.15,
            rootMargin: '0px 0px -50px 0px'
        });

        revealElements.forEach(el => {
            el.classList.add('reveal');
            revealObserver.observe(el);
        });
    }

    // ── Form Submit Loading State with Animation ──────────────────────────
    const profileForm = document.getElementById('profileForm');
    if (profileForm) {
        profileForm.addEventListener('submit', (e) => {
            const submitBtn = document.getElementById('submitBtn');
            if (submitBtn) {
                const btnText = submitBtn.querySelector('.btn-text');
                const btnLoader = submitBtn.querySelector('.btn-loader');
                if (btnText) btnText.style.display = 'none';
                if (btnLoader) btnLoader.style.display = 'inline-block';
                submitBtn.disabled = true;
                submitBtn.style.opacity = '0.7';
                submitBtn.style.cursor = 'not-allowed';
            }
        });
    }

    // ── Income Formatter with Animation ───────────────────────────────────
    const incomeInput = document.getElementById('income');
    if (incomeInput) {
        incomeInput.addEventListener('blur', () => {
            const val = parseFloat(incomeInput.value);
            if (!isNaN(val)) {
                const hint = incomeInput.nextElementSibling;
                if (hint && hint.classList.contains('form-hint')) {
                    hint.textContent = `= ₹${val.toLocaleString('en-IN')} per year`;
                    hint.style.opacity = '0';
                    setTimeout(() => {
                        hint.style.transition = 'opacity 0.3s ease';
                        hint.style.opacity = '1';
                    }, 50);
                }
            }
        });
    }

    // ── Scheme Cards Stagger Animation ────────────────────────────────────
    const schemeCards = document.querySelectorAll('.scheme-card');
    if (schemeCards.length > 0 && 'IntersectionObserver' in window) {
        const cardObserver = new IntersectionObserver((entries) => {
            entries.forEach((entry) => {
                if (entry.isIntersecting) {
                    // Get the index for stagger delay
                    const index = Array.from(schemeCards).indexOf(entry.target);
                    const delay = Math.min(index * 50, 1000); // Max 1s delay
                    
                    setTimeout(() => {
                        entry.target.style.animationPlayState = 'running';
                    }, delay);
                    
                    cardObserver.unobserve(entry.target);
                }
            });
        }, { 
            threshold: 0.1,
            rootMargin: '0px 0px -100px 0px'
        });

        schemeCards.forEach((card, index) => {
            card.style.animationPlayState = 'paused';
            card.style.animationDelay = '0s';
            cardObserver.observe(card);
        });
    }

    // ── Auto-dismiss Flash Messages with Slide Animation ──────────────────
    const flashes = document.querySelectorAll('.flash');
    flashes.forEach(flash => {
        // Add close button functionality
        const closeBtn = flash.querySelector('.flash-close');
        if (closeBtn) {
            closeBtn.addEventListener('click', () => {
                flash.style.opacity = '0';
                flash.style.transform = 'translateX(120%)';
                setTimeout(() => flash.remove(), 300);
            });
        }
        
        // Auto-dismiss after 5 seconds
        setTimeout(() => {
            flash.style.opacity = '0';
            flash.style.transform = 'translateX(120%)';
            setTimeout(() => flash.remove(), 300);
        }, 5000);
    });

    // ── Smooth Scroll for Anchor Links ────────────────────────────────────
    document.querySelectorAll('a[href^="#"]').forEach(anchor => {
        anchor.addEventListener('click', (e) => {
            const target = document.querySelector(anchor.getAttribute('href'));
            if (target) {
                e.preventDefault();
                const navHeight = navbar ? navbar.offsetHeight : 0;
                const targetPos = target.getBoundingClientRect().top + window.pageYOffset - navHeight - 20;
                
                window.scrollTo({
                    top: targetPos,
                    behavior: 'smooth'
                });
            }
        });
    });

    // ── Active Navigation Link Highlight ──────────────────────────────────
    const currentPath = window.location.pathname;
    document.querySelectorAll('.nav-link').forEach(link => {
        if (link.getAttribute('href') === currentPath) {
            link.style.color = 'var(--text-primary)';
            link.style.background = 'var(--bg-card-hover)';
        }
    });

    // ── Hover 3D Tilt Effect for Cards ────────────────────────────────────
    const tiltCards = document.querySelectorAll('.scheme-card, .stat, .summary-stat');
    tiltCards.forEach(card => {
        card.addEventListener('mousemove', (e) => {
            const rect = card.getBoundingClientRect();
            const x = e.clientX - rect.left;
            const y = e.clientY - rect.top;
            
            const centerX = rect.width / 2;
            const centerY = rect.height / 2;
            
            const rotateX = (y - centerY) / 20;
            const rotateY = (centerX - x) / 20;
            
            card.style.transform = `perspective(1000px) rotateX(${rotateX}deg) rotateY(${rotateY}deg) translateZ(10px)`;
        });
        
        card.addEventListener('mouseleave', () => {
            card.style.transform = '';
        });
    });

    // ── Typing Effect for Hero Title (optional) ───────────────────────────
    const gradientText = document.querySelector('.gradient-text');
    if (gradientText && window.innerWidth > 768) {
        const text = gradientText.textContent;
        gradientText.textContent = '';
        gradientText.style.opacity = '1';
        
        let i = 0;
        const typeWriter = () => {
            if (i < text.length) {
                gradientText.textContent += text.charAt(i);
                i++;
                setTimeout(typeWriter, 80);
            }
        };
        
        setTimeout(typeWriter, 600);
    }

    // ── Scroll Progress Indicator ─────────────────────────────────────────
    const progressBar = document.createElement('div');
    progressBar.style.cssText = `
        position: fixed;
        top: 0;
        left: 0;
        height: 3px;
        background: linear-gradient(90deg, #667eea, #764ba2, #f093fb);
        width: 0%;
        z-index: 9999;
        transition: width 0.1s ease;
    `;
    document.body.appendChild(progressBar);

    window.addEventListener('scroll', () => {
        const winScroll = document.body.scrollTop || document.documentElement.scrollTop;
        const height = document.documentElement.scrollHeight - document.documentElement.clientHeight;
        const scrolled = (winScroll / height) * 100;
        progressBar.style.width = scrolled + '%';
    });

    // ── Magnetic Button Effect ───────────────────────────────────────────
    const buttons = document.querySelectorAll('.btn-primary, .btn-apply');
    buttons.forEach(btn => {
        btn.addEventListener('mousemove', (e) => {
            const rect = btn.getBoundingClientRect();
            const x = e.clientX - rect.left - rect.width / 2;
            const y = e.clientY - rect.top - rect.height / 2;
            
            btn.style.transform = `translate(${x * 0.1}px, ${y * 0.1}px)`;
        });
        
        btn.addEventListener('mouseleave', () => {
            btn.style.transform = '';
        });
    });

    // ── Form Input Focus Animation ────────────────────────────────────────
    const formInputs = document.querySelectorAll('.form-input, .form-select');
    formInputs.forEach(input => {
        input.addEventListener('focus', () => {
            input.parentElement.style.transform = 'translateY(-2px)';
            input.parentElement.style.transition = 'transform 0.2s ease';
        });
        
        input.addEventListener('blur', () => {
            input.parentElement.style.transform = '';
        });
    });

    // ── Easter Egg: Konami Code ──────────────────────────────────────────
    let konamiCode = [];
    const konamiSequence = ['ArrowUp', 'ArrowUp', 'ArrowDown', 'ArrowDown', 'ArrowLeft', 'ArrowRight', 'ArrowLeft', 'ArrowRight', 'b', 'a'];
    
    document.addEventListener('keydown', (e) => {
        konamiCode.push(e.key);
        konamiCode = konamiCode.slice(-10);
        
        if (konamiCode.join('') === konamiSequence.join('')) {
            document.body.style.animation = 'rainbow 2s linear infinite';
            setTimeout(() => {
                document.body.style.animation = '';
            }, 5000);
        }
    });

    // ═══════════════════════════════════════════════════════════════════════
    // CHATBOT FUNCTIONALITY
    // ═══════════════════════════════════════════════════════════════════════

    const chatToggleBtn = document.getElementById('chat-toggle');
    const chatWindow = document.getElementById('chat-window');
    const closeChatBtn = document.getElementById('close-chat');
    const chatInput = document.getElementById('chat-input');
    const sendMessageBtn = document.getElementById('send-message');
    const chatMessages = document.getElementById('chat-messages');
    const notificationBadge = document.querySelector('.chat-notification-badge');

    // Generate unique session ID
    let sessionId = localStorage.getItem('chat-session-id');
    if (!sessionId) {
        sessionId = 'user_' + Math.random().toString(36).substr(2, 9);
        localStorage.setItem('chat-session-id', sessionId);
    }

    // Toggle chat window
    if (chatToggleBtn) {
        chatToggleBtn.addEventListener('click', () => {
            chatWindow.classList.toggle('active');
            if (chatWindow.classList.contains('active')) {
                chatInput.focus();
                if (notificationBadge) {
                    notificationBadge.classList.add('hidden');
                }
            }
        });
    }

    // Close chat window
    if (closeChatBtn) {
        closeChatBtn.addEventListener('click', () => {
            chatWindow.classList.remove('active');
        });
    }

    // Send message on button click
    if (sendMessageBtn) {
        sendMessageBtn.addEventListener('click', () => {
            sendChatMessage();
        });
    }

    // Send message on Enter key
    if (chatInput) {
        chatInput.addEventListener('keypress', (e) => {
            if (e.key === 'Enter') {
                sendChatMessage();
            }
        });
    }

    // Function to send a chat message
    async function sendChatMessage() {
        const message = chatInput.value.trim();
        if (!message) return;

        // Clear input
        chatInput.value = '';

        // Add user message to chat
        addMessageToChat(message, 'user');

        // Show typing indicator
        showTypingIndicator();

        try {
            // Send message to backend
            const response = await fetch('/api/chat', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                },
                body: JSON.stringify({
                    message: message,
                    session_id: sessionId
                })
            });

            if (!response.ok) {
                throw new Error('Network response was not ok');
            }

            const data = await response.json();

            // Remove typing indicator
            removeTypingIndicator();

            // Add bot response to chat
            addMessageToChat(data.response, 'bot', data.suggestions, data.schemes);

        } catch (error) {
            console.error('Chat error:', error);
            removeTypingIndicator();
            addMessageToChat('Sorry, I encountered an error. Please try again.', 'bot');
        }
    }

    // Function to add a message to the chat
    function addMessageToChat(text, sender, suggestions = null, schemes = null) {
        const messageDiv = document.createElement('div');
        messageDiv.className = `message ${sender}-message`;

        const contentDiv = document.createElement('div');
        contentDiv.className = 'message-content';

        // Format text with line breaks
        const formattedText = text.replace(/\n/g, '<br>');
        contentDiv.innerHTML = `<p>${formattedText}</p>`;

        // Add scheme cards if present
        if (schemes && schemes.length > 0) {
            schemes.slice(0, 3).forEach(scheme => {
                const schemeCard = document.createElement('div');
                schemeCard.className = 'chat-scheme-card';
                schemeCard.innerHTML = `
                    <h4 class="chat-scheme-title">${scheme.scheme_name}</h4>
                    <p class="chat-scheme-details">
                        State: ${scheme.state || 'Not specified'} | 
                        Match: ${scheme.score}/6
                    </p>
                `;
                schemeCard.style.cursor = 'pointer';
                schemeCard.addEventListener('click', () => {
                    window.location.href = `/scheme/${scheme.scheme_id}`;
                });
                contentDiv.appendChild(schemeCard);
            });

            if (schemes.length > 3) {
                const moreText = document.createElement('p');
                moreText.innerHTML = `<em>+${schemes.length - 3} more schemes available</em>`;
                moreText.style.fontSize = '12px';
                moreText.style.color = 'var(--text-secondary)';
                moreText.style.marginTop = '8px';
                contentDiv.appendChild(moreText);
            }
        }

        // Add suggestion buttons if present
        if (suggestions && suggestions.length > 0) {
            const suggestionsDiv = document.createElement('div');
            suggestionsDiv.className = 'suggestion-buttons';
            
            suggestions.forEach(suggestion => {
                const btn = document.createElement('button');
                btn.className = 'suggestion-btn';
                btn.textContent = suggestion;
                btn.addEventListener('click', () => {
                    chatInput.value = suggestion;
                    sendChatMessage();
                });
                suggestionsDiv.appendChild(btn);
            });
            
            contentDiv.appendChild(suggestionsDiv);
        }

        messageDiv.appendChild(contentDiv);
        chatMessages.appendChild(messageDiv);

        // Scroll to bottom
        chatMessages.scrollTop = chatMessages.scrollHeight;
    }

    // Function to show typing indicator
    function showTypingIndicator() {
        const typingDiv = document.createElement('div');
        typingDiv.className = 'message bot-message typing-indicator-container';
        typingDiv.id = 'typing-indicator';
        typingDiv.innerHTML = `
            <div class="typing-indicator">
                <div class="typing-dot"></div>
                <div class="typing-dot"></div>
                <div class="typing-dot"></div>
            </div>
        `;
        chatMessages.appendChild(typingDiv);
        chatMessages.scrollTop = chatMessages.scrollHeight;
    }

    // Function to remove typing indicator
    function removeTypingIndicator() {
        const typingIndicator = document.getElementById('typing-indicator');
        if (typingIndicator) {
            typingIndicator.remove();
        }
    }

    // Handle suggestion buttons in initial message
    document.addEventListener('click', (e) => {
        if (e.target.classList.contains('suggestion-btn')) {
            chatInput.value = e.target.textContent;
            sendChatMessage();
        }
    });

    // Show notification badge after 30 seconds if chat not opened
    setTimeout(() => {
        if (!chatWindow.classList.contains('active') && notificationBadge) {
            notificationBadge.classList.remove('hidden');
        }
    }, 30000);


    // ── Performance: Reduce Motion for Accessibility ──────────────────────
    const prefersReducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)');
    if (prefersReducedMotion.matches) {
        // Disable animations for users who prefer reduced motion
        document.querySelectorAll('*').forEach(el => {
            el.style.animation = 'none';
            el.style.transition = 'none';
        });
    }

});

// ── Rainbow animation for easter egg ──────────────────────────
const style = document.createElement('style');
style.textContent = `
    @keyframes rainbow {
        0% { filter: hue-rotate(0deg); }
        100% { filter: hue-rotate(360deg); }
    }
`;
document.head.appendChild(style);
