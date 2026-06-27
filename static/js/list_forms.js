function isValidEmail(email) {
    const re = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
    return re.test(email);
}

function showCopySuccess(button, successIcon = 'bi-check-lg', defaultIcon = 'bi-clipboard') {
    const originalHTML = button.innerHTML;
    const originalClass = button.className;

    button.innerHTML = `<i class="bi ${successIcon}"></i>`;
    button.classList.remove('btn-outline-secondary', 'btn-primary');
    button.classList.add('btn-success');

    setTimeout(() => {
        button.innerHTML = originalHTML;
        button.className = originalClass;
    }, 2000);
}

function copyToClipboard(elementId, button) {
    const input = document.getElementById(elementId);
    if (!input) return;

    input.select();
    input.setSelectionRange(0, 99999);

    navigator.clipboard.writeText(input.value)
        .then(() => {
            showCopySuccess(button);
        })
        .catch(err => {
            console.error('Ошибка копирования:', err);
            document.execCommand('copy');
            showCopySuccess(button);
        });
}

function copySurveyLink(button) {
    const link = button.getAttribute('data-link');
    if (!link) {
        console.error('Ссылка не найдена');
        return;
    }

    navigator.clipboard.writeText(link)
        .then(() => {
            showCopySuccess(button, 'bi-check', 'bi-copy');
        })
        .catch(err => {
            console.error('Ошибка копирования:', err);
            const textarea = document.createElement('textarea');
            textarea.value = link;
            document.body.appendChild(textarea);
            textarea.select();
            document.execCommand('copy');
            document.body.removeChild(textarea);
            showCopySuccess(button, 'bi-check', 'bi-copy');
        });
}

function sendByEmail(formId) {
    const emailInput = document.getElementById(`emailInput${formId}`);
    if (!emailInput) return;

    const email = emailInput.value.trim();

    if (!email || !isValidEmail(email)) {
        alert('Пожалуйста, введите корректный email адрес');
        emailInput.focus();
        return;
    }

    const linkInput = document.getElementById(`surveyLink${formId}`);
    if (!linkInput) return;

    const link = linkInput.value;
    const subject = encodeURIComponent('Приглашение к участию в опросе');
    const body = encodeURIComponent(`Здравствуйте!\n\nПриглашаем вас принять участие в опросе по ссылке:\n${link}\n\nС уважением, команда Мастерской Форм`);

    window.location.href = `mailto:${email}?subject=${subject}&body=${body}`;
    emailInput.value = '';
}

function downloadQR(formId, formTitle) {
    const qrImg = document.getElementById(`qrCode${formId}`);
    if (!qrImg) {
        console.error('QR-код не найден');
        return;
    }

    const link = document.createElement('a');
    link.href = qrImg.src;
    link.download = `qr-${formTitle || 'survey'}-${formId}.png`;
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
}

document.addEventListener('DOMContentLoaded', function () {
    document.querySelectorAll('.survey-card').forEach(function (card) {
        const editUrl = card.getAttribute('data-edit-url');

        card.addEventListener('click', function (e) {
            if (!e.target.closest('.dropdown') && !e.target.closest('.dropdown-menu')) {
                if (editUrl) {
                    window.location.href = editUrl;
                }
            }
        });

        card.addEventListener('mouseenter', function () {
            this.classList.add('shadow', 'border-primary');
        });

        card.addEventListener('mouseleave', function () {
            this.classList.remove('shadow', 'border-primary');
        });
    });

    const filterForm = document.getElementById('filterForm');
    const statusFilter = document.getElementById('statusFilter');
    const sortBy = document.getElementById('sortBy');
    const resetBtn = document.getElementById('resetFilters');
    const searchInput = document.getElementById('searchInput');
    const pageInput = document.getElementById('pageInput');

    function submitForm() {
        if (pageInput) pageInput.value = '1';
        if (filterForm) filterForm.submit();
    }

    if (statusFilter) {
        statusFilter.addEventListener('change', submitForm);
    }

    if (sortBy) {
        sortBy.addEventListener('change', submitForm);
    }

    if (searchInput) {
        searchInput.addEventListener('keypress', function (e) {
            if (e.key === 'Enter') {
                e.preventDefault();
                submitForm();
            }
        });
    }

    if (resetBtn) {
        resetBtn.addEventListener('click', function () {
            if (searchInput) searchInput.value = '';
            if (statusFilter) statusFilter.value = 'all';
            if (sortBy) sortBy.value = 'date_created_desc';
            submitForm();
        });
    }

    const shareModals = document.querySelectorAll('[id^="shareModal"]');
    shareModals.forEach(modal => {
        modal.addEventListener('shown.bs.modal', function () {
            const qrImg = this.querySelector('[id^="qrCode"]');
            if (qrImg) {
                qrImg.style.opacity = '0';
                qrImg.style.transition = 'opacity 0.5s ease';
                setTimeout(() => {
                    qrImg.style.opacity = '1';
                }, 100);
            }
        });
    });

    document.querySelectorAll('[data-copy-link]').forEach(btn => {
        btn.addEventListener('click', function (e) {
            e.stopPropagation();
            copySurveyLink(this);
        });
    });
});
