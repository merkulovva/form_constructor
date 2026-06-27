document.addEventListener('DOMContentLoaded', function() {
    const filterForm = document.getElementById('filterForm');
    const statusFilter = document.getElementById('statusFilter');
    const answersFilter = document.getElementById('answersFilter');
    const sortBy = document.getElementById('sortBy');
    const resetBtn = document.getElementById('resetFilters');
    const resetFiltersBtn = document.getElementById('resetFiltersBtn');
    const searchInput = document.getElementById('searchInput');
    const pageInput = document.getElementById('pageInput');
    
    function submitForm() {
        if (pageInput) {
            pageInput.value = '1';
        }
        if (filterForm) {
            filterForm.submit();
        }
    }
    
    function resetAllFilters() {
        if (searchInput) searchInput.value = '';
        if (statusFilter) statusFilter.value = 'all';
        if (answersFilter) answersFilter.value = 'all';
        if (sortBy) sortBy.value = 'date_created_desc';
        submitForm();
    }
    
    if (statusFilter) {
        statusFilter.addEventListener('change', submitForm);
    }
    
    if (answersFilter) {
        answersFilter.addEventListener('change', submitForm);
    }
    
    if (sortBy) {
        sortBy.addEventListener('change', submitForm);
    }
    
    if (searchInput) {
        searchInput.addEventListener('keypress', function(e) {
            if (e.key === 'Enter') {
                e.preventDefault();
                submitForm();
            }
        });
    }
    
    if (resetBtn) {
        resetBtn.addEventListener('click', resetAllFilters);
    }
    
    if (resetFiltersBtn) {
        resetFiltersBtn.addEventListener('click', resetAllFilters);
    }
});

function showNotification(message, type) {
    const notificationBar = document.getElementById('notificationBar');
    const notificationMessage = document.getElementById('notificationMessage');
    
    if (!notificationBar || !notificationMessage) return;
    
    notificationBar.className = 'alert alert-dismissible fade show mb-3';
    
    const typeMap = {
        'info': 'alert-info',
        'success': 'alert-success',
        'warning': 'alert-warning',
        'danger': 'alert-danger'
    };
    
    notificationBar.classList.add(typeMap[type] || 'alert-info');
    notificationMessage.textContent = message;
    notificationBar.style.display = 'block';
    
    setTimeout(function() {
        notificationBar.style.display = 'none';
    }, 5000);
}

window.showNotification = showNotification;