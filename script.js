/* ==========================================
   HBA Academy - JavaScript
   Animations, Interactivity, Scroll Reveal
   ========================================== */

document.addEventListener('DOMContentLoaded', () => {

    // ========== SCROLL REVEAL ==========
    const revealElements = document.querySelectorAll('.reveal-up, .reveal-float');
    
    const revealObserver = new IntersectionObserver((entries) => {
        entries.forEach((entry, index) => {
            if (entry.isIntersecting) {
                // Stagger the animation
                setTimeout(() => {
                    entry.target.classList.add('revealed');
                }, index * 100);
                revealObserver.unobserve(entry.target);
            }
        });
    }, {
        threshold: 0.1,
        rootMargin: '0px 0px -50px 0px'
    });

    revealElements.forEach(el => revealObserver.observe(el));

    // ========== NAVBAR SCROLL EFFECT ==========
    const navbar = document.getElementById('navbar');
    let lastScroll = 0;

    window.addEventListener('scroll', () => {
        const currentScroll = window.pageYOffset;
        
        if (currentScroll > 100) {
            navbar.style.boxShadow = '0 8px 40px rgba(0, 0, 0, 0.1)';
            navbar.style.background = 'rgba(255, 255, 255, 0.98)';
        } else {
            navbar.style.boxShadow = '0 4px 30px rgba(0, 0, 0, 0.06)';
            navbar.style.background = 'rgba(255, 255, 255, 0.95)';
        }

        lastScroll = currentScroll;
    });

    // ========== MOBILE MENU TOGGLE ==========
    const mobileToggle = document.getElementById('mobileToggle');
    const navLinks = document.getElementById('navLinks');

    if (mobileToggle) {
        mobileToggle.addEventListener('click', () => {
            mobileToggle.classList.toggle('active');
            navLinks.classList.toggle('mobile-open');
        });

        // Close mobile menu when clicking a link
        navLinks.querySelectorAll('.nav-link').forEach(link => {
            link.addEventListener('click', () => {
                mobileToggle.classList.remove('active');
                navLinks.classList.remove('mobile-open');
            });
        });
    }

    // ========== COUNTER ANIMATION ==========
    const counters = document.querySelectorAll('.badge-number');
    
    const counterObserver = new IntersectionObserver((entries) => {
        entries.forEach(entry => {
            if (entry.isIntersecting) {
                const target = parseInt(entry.target.getAttribute('data-target'));
                animateCounter(entry.target, target);
                counterObserver.unobserve(entry.target);
            }
        });
    }, { threshold: 0.5 });

    counters.forEach(counter => counterObserver.observe(counter));

    function animateCounter(element, target) {
        const duration = 2000;
        const increment = target / (duration / 16);
        let current = 0;

        const timer = setInterval(() => {
            current += increment;
            if (current >= target) {
                element.textContent = target;
                clearInterval(timer);
            } else {
                element.textContent = Math.floor(current);
            }
        }, 16);
    }

    // ========== COURSE CATEGORY TABS & PAGINATION ==========
    const tabButtons = document.querySelectorAll('.tab-btn');
    const domainGroups = document.querySelectorAll('.domain-group');
    const courseGrid = document.getElementById('courseGrid');
    const courseCards = document.querySelectorAll('#courseGrid .course-card');
    const paginationContainer = document.getElementById('paginationContainer');
    const pagination = document.getElementById('pagination');

    let itemsPerPage = 6;
    let currentPage = 1;
    let currentCategory = 'all'; // Default for formations.html

    // Identify if we are on the formations page
    const isFormationsPage = window.location.pathname.includes('formations.html');

    tabButtons.forEach(btn => {
        btn.addEventListener('click', () => {
            // Remove active from all sub-option buttons
            tabButtons.forEach(b => b.classList.remove('active'));
            btn.classList.add('active');

            // Manage domain group active state
            domainGroups.forEach(group => group.classList.remove('has-active'));
            const parentGroup = btn.closest('.domain-group');
            if (parentGroup) {
                parentGroup.classList.add('has-active');
            }

            currentCategory = btn.getAttribute('data-category');
            currentPage = 1; // Reset to page 1 on filter change

            updateFilteredDisplay();
        });
    });

    function updateFilteredDisplay() {
        if (!courseGrid) return;

        // 1. Get filtered list
        const filteredCards = Array.from(courseCards).filter(card => {
            return currentCategory === 'all' || card.getAttribute('data-category') === currentCategory;
        });

        // 2. Handle Pagination if on formations page
        if (isFormationsPage) {
            const totalItems = filteredCards.length;
            const totalPages = Math.ceil(totalItems / itemsPerPage);

            // Hide all first
            courseCards.forEach(card => {
                card.classList.add('hidden');
                card.style.display = 'none';
            });

            // Show current page items
            const start = (currentPage - 1) * itemsPerPage;
            const end = start + itemsPerPage;
            const pageItems = filteredCards.slice(start, end);

            pageItems.forEach((card, index) => {
                card.classList.remove('hidden');
                card.style.display = 'block';
                card.style.opacity = '0';
                card.style.transform = 'translateY(20px)';
                setTimeout(() => {
                    card.style.transition = 'opacity 0.4s ease, transform 0.4s ease';
                    card.style.opacity = '1';
                    card.style.transform = 'translateY(0)';
                }, index * 80);
            });

            // Update Pagination UI
            renderPagination(totalPages);
        } else {
            // Index page behavior: just filter or show 6
            courseCards.forEach((card, index) => {
                const matches = currentCategory === 'all' || card.getAttribute('data-category') === currentCategory;
                if (matches) {
                    card.classList.remove('hidden');
                    card.style.display = 'block';
                } else {
                    card.classList.add('hidden');
                    card.style.display = 'none';
                }
            });
        }
    }

    function renderPagination(totalPages) {
        if (!pagination || !paginationContainer) return;

        if (totalPages <= 1) {
            paginationContainer.style.display = 'none';
            return;
        }

        paginationContainer.style.display = 'flex';
        pagination.innerHTML = '';

        for (let i = 1; i <= totalPages; i++) {
            const pageLink = document.createElement('button');
            pageLink.classList.add('page-link');
            if (i === currentPage) pageLink.classList.add('active');
            pageLink.textContent = i;
            
            pageLink.addEventListener('click', () => {
                currentPage = i;
                updateFilteredDisplay();
                // Scroll to grid top
                const gridTop = courseGrid.getBoundingClientRect().top + window.pageYOffset - 150;
                window.scrollTo({ top: gridTop, behavior: 'smooth' });
            });

            pagination.appendChild(pageLink);
        }
    }

    // Initialize
    if (isFormationsPage) {
        // Formations page starts with 'all' active
        const allTab = document.querySelector('.tab-btn[data-category="all"]');
        if (allTab) {
            allTab.classList.add('active');
            currentCategory = 'all';
            updateFilteredDisplay();
        }
    } else {
        // Home page: Show first 6 courses, no category selected
        courseCards.forEach((card, index) => {
            if (index < 6) {
                card.classList.remove('hidden');
                card.style.display = 'block';
            } else {
                card.classList.add('hidden');
                card.style.display = 'none';
            }
        });
    }

    // ========== FAQ ACCORDION ==========
    const faqItems = document.querySelectorAll('.faq-item');

    faqItems.forEach(item => {
        const question = item.querySelector('.faq-question');
        
        question.addEventListener('click', () => {
            const isActive = item.classList.contains('active');
            
            // Close all other items
            faqItems.forEach(i => i.classList.remove('active'));
            
            // Toggle current item
            if (!isActive) {
                item.classList.add('active');
            }
        });
    });

    // ========== MODULE ACCORDION (Course Detail Pages) ==========
    const moduleHeaders = document.querySelectorAll('.module-header');

    moduleHeaders.forEach(header => {
        header.addEventListener('click', () => {
            const isActive = header.classList.contains('active');
            const content = header.nextElementSibling;

            // Close all other modules
            moduleHeaders.forEach(h => {
                h.classList.remove('active');
                const c = h.nextElementSibling;
                if (c) c.style.maxHeight = null;
            });

            // Toggle current module
            if (!isActive) {
                header.classList.add('active');
                if (content) content.style.maxHeight = content.scrollHeight + 'px';
            }
        });
    });

    // ========== SMOOTH SCROLL FOR ANCHOR LINKS ==========
    document.querySelectorAll('a[href^="#"]').forEach(anchor => {
        anchor.addEventListener('click', function(e) {
            const href = this.getAttribute('href');
            if (href === '#') return;
            
            e.preventDefault();
            const target = document.querySelector(href);
            if (target) {
                const navHeight = navbar.offsetHeight + 32;
                const targetPosition = target.offsetTop - navHeight;
                
                window.scrollTo({
                    top: targetPosition,
                    behavior: 'smooth'
                });
            }
        });
    });

    // ========== NEWSLETTER FORM ==========
    const newsletterForm = document.getElementById('newsletterForm');
    if (newsletterForm) {
        newsletterForm.addEventListener('submit', (e) => {
            e.preventDefault();
            const input = newsletterForm.querySelector('.newsletter-input');
            if (input.value) {
                // Simple feedback animation  
                const btn = newsletterForm.querySelector('.newsletter-btn');
                btn.innerHTML = '✓';
                btn.style.background = '#4CAF50';
                input.value = '';
                
                setTimeout(() => {
                    btn.innerHTML = '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><line x1="22" y1="2" x2="11" y2="13"/><polygon points="22 2 15 22 11 13 2 9 22 2"/></svg>';
                    btn.style.background = '';
                }, 3000);
            }
        });
    }

    // ========== ACTIVE NAV LINK ON SCROLL ==========
    const sections = document.querySelectorAll('section[id]');
    
    window.addEventListener('scroll', () => {
        const scrollPos = window.pageYOffset + 150;
        
        sections.forEach(section => {
            const sectionTop = section.offsetTop;
            const sectionHeight = section.offsetHeight;
            const sectionId = section.getAttribute('id');
            
            if (scrollPos >= sectionTop && scrollPos < sectionTop + sectionHeight) {
                document.querySelectorAll('.nav-link').forEach(link => {
                    link.classList.remove('active');
                    const href = link.getAttribute('href');
                    if (href === `#${sectionId}` || 
                        (sectionId === 'hero' && href === '#')) {
                        link.classList.add('active');
                    }
                });
            }
        });
    });

    // ========== PARALLAX GRID BACKGROUND ==========
    const heroGrid = document.querySelector('.hero-grid-bg');
    
    if (heroGrid) {
        window.addEventListener('scroll', () => {
            const scrolled = window.pageYOffset;
            heroGrid.style.transform = `translateY(${scrolled * 0.3}px)`;
        });
    }

});

/* ===========================================================
   ANALYTICS TRACKING
   =========================================================== */
(function initAnalytics() {
    // Disable tracking for admin pages
    if (window.location.pathname.includes('/admin/')) return;

    function uuidv4() {
        return 'xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx'.replace(/[xy]/g, function(c) {
            var r = Math.random() * 16 | 0, v = c === 'x' ? r : (r & 0x3 | 0x8);
            return v.toString(16);
        });
    }

    let visitor_id = localStorage.getItem('hba_visitor_id');
    if (!visitor_id) {
        visitor_id = uuidv4();
        localStorage.setItem('hba_visitor_id', visitor_id);
    }

    let session_id = sessionStorage.getItem('hba_session_id');
    if (!session_id) {
        session_id = uuidv4();
        sessionStorage.setItem('hba_session_id', session_id);
    }

    const page_path = window.location.pathname || '/';
    let startTime = Date.now();

    async function sendPing() {
        let region = sessionStorage.getItem('hba_visitor_region');
        
        if (!region) {
            try {
                const res = await fetch('https://ipapi.co/json/');
                const data = await res.json();
                region = data.city ? `${data.city}, ${data.country_name}` : 'Inconnue';
                sessionStorage.setItem('hba_visitor_region', region);
            } catch (e) {
                region = 'Inconnue';
            }
        }

        const duration = Math.floor((Date.now() - startTime) / 1000);
        
        fetch('/api/track', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                visitor_id,
                session_id,
                page_path,
                region,
                duration
            }),
            keepalive: true
        }).catch(() => {});
    }

    // Delay initial ping slightly to not block page rendering
    setTimeout(sendPing, 1000);
    
    // Send periodic updates every 15 seconds to track accurate duration
    setInterval(sendPing, 15000);
    
    // Send final tracking on page leave
    window.addEventListener('beforeunload', sendPing);
})();
