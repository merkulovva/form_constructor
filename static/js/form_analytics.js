(function() {
    'use strict';

    window.numericCharts = {};
    window.choiceCharts = {};
    window.rankingCharts = {};
    window.datetimeCharts = {};
    window.datetimeChartData = {};
    window.choiceChartData = {};
    window.rankingChartData = {};
    window.respondentsData = {};
    window.currentCrossTabData = null;
    window.crossTabChartData = null;

    function escapeHtml(text) {
        if (!text) return '';
        var div = document.createElement('div');
        div.textContent = text;
        return div.innerHTML;
    }

    function declension(n, one, two, five) {
        n = Math.abs(n) % 100;
        if (n > 10 && n < 20) return five;
        n = n % 10;
        if (n === 1) return one;
        if (n >= 2 && n <= 4) return two;
        return five;
    }

    function getCorrelationColor(coefficient) {
        var abs = Math.abs(coefficient);
        if (abs >= 0.7) return 'rgba(220, 53, 69, 0.2)';
        if (abs >= 0.5) return 'rgba(255, 193, 7, 0.2)';
        if (abs >= 0.3) return 'rgba(13, 110, 253, 0.2)';
        return 'rgba(108, 117, 125, 0.1)';
    }

    function formatDatetimeValue(dateStr, viewType) {
        if (!dateStr || dateStr === 'None' || dateStr === '—') return '—';
        try {
            var date;
            if (typeof dateStr === 'string' && dateStr.match(/^\d{4}-\d{2}-\d{2}/)) {
                var isoString = dateStr.replace(' ', 'T');
                date = new Date(isoString);
            } else {
                date = new Date(dateStr);
            }

            if (!isNaN(date.getTime())) {
                if (viewType === '1') {
                    var day = date.getDate().toString().padStart(2, '0');
                    var month = (date.getMonth() + 1).toString().padStart(2, '0');
                    var year = date.getFullYear();
                    return day + '.' + month + '.' + year;
                } else if (viewType === '2') {
                    var hours = date.getHours().toString().padStart(2, '0');
                    var minutes = date.getMinutes().toString().padStart(2, '0');
                    return hours + ':' + minutes;
                } else {
                    var _day = date.getDate().toString().padStart(2, '0');
                    var _month = (date.getMonth() + 1).toString().padStart(2, '0');
                    var _year = date.getFullYear();
                    var _hours = date.getHours().toString().padStart(2, '0');
                    var _minutes = date.getMinutes().toString().padStart(2, '0');
                    return _day + '.' + _month + '.' + _year + ' ' + _hours + ':' + _minutes;
                }
            }
            return dateStr;
        } catch (e) {
            return dateStr;
        }
    }

    function renderNumericChart(questionId, type) {
        var valuesScript = document.getElementById('numeric-values-raw-' + questionId);
        if (!valuesScript) return false;

        var values;
        try {
            var content = valuesScript.textContent;
            if (!content || content === '[]') return false;
            values = JSON.parse(content);
        } catch (e) {
            return false;
        }

        if (!values || values.length === 0) return false;

        var filteredValues = values.filter(function(v) {
            if (v === null || v === undefined) return false;
            if (typeof v === 'string' && v.trim() === '') return false;
            if (typeof v === 'number' && isNaN(v)) return false;
            var num = parseFloat(v);
            if (isNaN(num)) return false;
            return true;
        });

        if (filteredValues.length === 0 && values.length > 0) {
            filteredValues = values.filter(function(v) {
                return v !== null && v !== undefined && v !== '';
            });
        }

        if (filteredValues.length === 0) {
            var canvas = document.getElementById('chart-numeric-' + questionId);
            if (canvas) {
                var ctx = canvas.getContext('2d');
                ctx.clearRect(0, 0, canvas.width, canvas.height);
                ctx.font = '14px Arial';
                ctx.fillStyle = '#6c757d';
                ctx.textAlign = 'center';
                ctx.fillText('Нет корректных числовых данных', canvas.width / 2, canvas.height / 2);
            }
            return false;
        }

        var canvas = document.getElementById('chart-numeric-' + questionId);
        if (!canvas) return false;

        var container = canvas.parentElement;
        if (container) {
            var rect = container.getBoundingClientRect();
            if (rect.width > 0 && rect.height > 0) {
                canvas.style.width = '100%';
                canvas.style.height = '100%';
                canvas.width = rect.width;
                canvas.height = rect.height;
            }
        }

        if (window.numericCharts[questionId]) {
            try {
                window.numericCharts[questionId].destroy();
            } catch (e) {}
            delete window.numericCharts[questionId];
        }

        var ctx = canvas.getContext('2d');

        var frequency = {};
        for (var i = 0; i < filteredValues.length; i++) {
            var v = filteredValues[i];
            var num = parseFloat(v);
            if (isNaN(num)) continue;
            var key = num.toFixed(2);
            frequency[key] = (frequency[key] || 0) + 1;
        }

        var sortedKeys = Object.keys(frequency).map(Number).sort(function(a, b) { return a - b; });

        if (sortedKeys.length === 0) {
            return false;
        }

        var labels = sortedKeys.map(function(k) {
            if (Math.abs(k) >= 1000000) return (k / 1000000).toFixed(1) + 'M';
            if (Math.abs(k) >= 1000) return (k / 1000).toFixed(1) + 'K';
            return k.toFixed(1);
        });
        var counts = sortedKeys.map(function(k) { return frequency[k.toFixed(2)]; });

        var chartConfig = null;

        try {
            if (type === 'histogram') {
                chartConfig = {
                    type: 'bar',
                    data: {
                        labels: labels,
                        datasets: [{
                            label: 'Количество ответов',
                            data: counts,
                            backgroundColor: '#0d6efd',
                            borderRadius: 4
                        }]
                    },
                    options: {
                        responsive: true,
                        maintainAspectRatio: true,
                        plugins: {
                            legend: {display: false},
                            tooltip: {callbacks: {label: function(ctx) { return ctx.raw + ' ответов'; }}}
                        },
                        scales: {
                            y: {
                                beginAtZero: true,
                                ticks: {stepSize: 1, precision: 0},
                                title: {display: true, text: 'Количество ответов'}
                            },
                            x: {
                                title: {display: true, text: 'Значение ответа'},
                                ticks: {autoSkip: true, maxRotation: 45}
                            }
                        }
                    }
                };
            } else if (type === 'line') {
                chartConfig = {
                    type: 'line',
                    data: {
                        labels: labels,
                        datasets: [{
                            label: 'Количество ответов',
                            data: counts,
                            borderColor: '#0d6efd',
                            backgroundColor: 'transparent',
                            borderWidth: 2,
                            pointRadius: 4,
                            pointHoverRadius: 6,
                            pointBackgroundColor: '#0d6efd',
                            pointBorderColor: '#ffffff',
                            pointBorderWidth: 2,
                            tension: 0.1,
                            fill: false
                        }]
                    },
                    options: {
                        responsive: true,
                        maintainAspectRatio: true,
                        plugins: {
                            tooltip: {callbacks: {label: function(ctx) { return ctx.raw + ' ответов'; }}},
                            legend: {position: 'top'}
                        },
                        scales: {
                            y: {
                                beginAtZero: true,
                                ticks: {stepSize: 1, precision: 0},
                                title: {display: true, text: 'Количество ответов'}
                            },
                            x: {
                                title: {display: true, text: 'Значение ответа'},
                                ticks: {autoSkip: true}
                            }
                        }
                    }
                };
            } else if (type === 'scatter') {
                var scatterData = [];
                for (var j = 0; j < sortedKeys.length; j++) {
                    var val = sortedKeys[j];
                    var count = counts[j];
                    scatterData.push({x: val, y: count});
                }

                chartConfig = {
                    type: 'scatter',
                    data: {
                        datasets: [{
                            label: 'Частота значений',
                            data: scatterData,
                            backgroundColor: '#0d6efd',
                            pointRadius: 6,
                            pointHoverRadius: 8,
                            pointBorderColor: '#ffffff',
                            pointBorderWidth: 2,
                            showLine: false
                        }]
                    },
                    options: {
                        responsive: true,
                        maintainAspectRatio: true,
                        plugins: {
                            tooltip: {
                                callbacks: {
                                    label: function(ctx) {
                                        return 'Значение: ' + ctx.parsed.x.toFixed(2) + ', Количество: ' + ctx.parsed.y;
                                    }
                                }
                            },
                            legend: {position: 'top'}
                        },
                        scales: {
                            x: {
                                title: {display: true, text: 'Значение ответа'}
                            },
                            y: {
                                title: {display: true, text: 'Количество ответов'},
                                beginAtZero: true,
                                ticks: {stepSize: 1, precision: 0}
                            }
                        }
                    }
                };
            } else if (type === 'horizontalBar') {
                chartConfig = {
                    type: 'bar',
                    data: {
                        labels: labels,
                        datasets: [{
                            label: 'Количество ответов',
                            data: counts,
                            backgroundColor: '#0d6efd',
                            borderRadius: 4
                        }]
                    },
                    options: {
                        indexAxis: 'y',
                        responsive: true,
                        maintainAspectRatio: true,
                        plugins: {
                            legend: {display: false},
                            tooltip: {callbacks: {label: function(ctx) { return ctx.raw + ' ответов'; }}}
                        },
                        scales: {
                            x: {
                                beginAtZero: true,
                                ticks: {stepSize: 1, precision: 0},
                                title: {display: true, text: 'Количество ответов'}
                            },
                            y: {
                                title: {display: true, text: 'Значение ответа'},
                                ticks: {autoSkip: true}
                            }
                        }
                    }
                };
            }
        } catch (error) {
            return false;
        }

        if (chartConfig) {
            try {
                window.numericCharts[questionId] = new Chart(ctx, chartConfig);
                setTimeout(function() {
                    if (window.numericCharts[questionId]) {
                        window.numericCharts[questionId].resize();
                        window.numericCharts[questionId].update();
                    }
                }, 50);
                return true;
            } catch (e) {
                return false;
            }
        }
        return false;
    }

    function renderChoiceChart(questionId, type, distribution, total) {
        var canvas = document.getElementById('chart-choice-' + questionId);
        if (!canvas) return false;

        if (window.choiceCharts[questionId]) {
            try {
                window.choiceCharts[questionId].destroy();
            } catch (e) {}
            delete window.choiceCharts[questionId];
        }

        var ctx = canvas.getContext('2d');
        var chartConfig = null;

        var container = canvas.parentElement;
        if (container) {
            var rect = container.getBoundingClientRect();
            canvas.style.width = '100%';
            canvas.style.height = '100%';
            canvas.width = Math.max(rect.width, 200);
            canvas.height = Math.max(rect.height, 200);
        }

        var colors = ['#0d6efd', '#198754', '#ffc107', '#dc3545', '#0dcaf0', '#d63384', '#6c757d', '#fd7e14', '#20c997', '#6610f2'];

        if (type === 'pie' || type === 'doughnut') {
            chartConfig = {
                type: type,
                data: {
                    labels: distribution.map(function(d) { return d.text; }),
                    datasets: [{data: distribution.map(function(d) { return d.count; }), backgroundColor: colors}]
                },
                options: {
                    responsive: true,
                    maintainAspectRatio: true,
                    plugins: {
                        legend: {position: 'bottom', labels: {font: {size: 11, boxWidth: 12}}},
                        tooltip: {callbacks: {label: function(ctx) { return ctx.label + ': ' + ctx.raw + ' (' + ((ctx.raw / total) * 100).toFixed(1) + '%)'; }}}
                    },
                    layout: {padding: 10}
                }
            };
        } else if (type === 'bar') {
            chartConfig = {
                type: 'bar',
                data: {
                    labels: distribution.map(function(d) { return d.text.length > 25 ? d.text.slice(0, 25) + '...' : d.text; }),
                    datasets: [{
                        label: 'Количество выборов',
                        data: distribution.map(function(d) { return d.count; }),
                        backgroundColor: '#0d6efd'
                    }]
                },
                options: {
                    responsive: true,
                    maintainAspectRatio: true,
                    plugins: {
                        legend: {display: false},
                        tooltip: {callbacks: {label: function(ctx) { return ctx.raw + ' выборов (' + ((ctx.raw / total) * 100).toFixed(1) + '%)'; }}}
                    },
                    scales: {
                        y: {beginAtZero: true, ticks: {stepSize: 1}, title: {display: true, text: 'Количество ответов'}},
                        x: {ticks: {autoSkip: true, maxRotation: 45, minRotation: 45}}
                    }
                }
            };
        } else if (type === 'horizontalBar') {
            chartConfig = {
                type: 'bar',
                data: {
                    labels: distribution.map(function(d) { return d.text.length > 25 ? d.text.slice(0, 25) + '...' : d.text; }),
                    datasets: [{
                        label: 'Количество выборов',
                        data: distribution.map(function(d) { return d.count; }),
                        backgroundColor: '#0d6efd'
                    }]
                },
                options: {
                    responsive: true,
                    maintainAspectRatio: true,
                    indexAxis: 'y',
                    plugins: {
                        legend: {display: false},
                        tooltip: {callbacks: {label: function(ctx) { return ctx.raw + ' выборов (' + ((ctx.raw / total) * 100).toFixed(1) + '%)'; }}}
                    },
                    scales: {
                        x: {beginAtZero: true, ticks: {stepSize: 1}, title: {display: true, text: 'Количество ответов'}}
                    }
                }
            };
        }

        if (chartConfig) {
            try {
                window.choiceCharts[questionId] = new Chart(ctx, chartConfig);
                window.choiceCharts[questionId].resize();
                return true;
            } catch (e) {
                return false;
            }
        }
        return false;
    }

    function renderRankingChart(questionId, variantsStats) {
        var canvas = document.getElementById('chart-ranking-' + questionId);
        if (!canvas) return;

        var validStats = variantsStats.filter(function(s) {
            return s.avg_position !== null && s.avg_position !== undefined;
        }).sort(function(a, b) { return a.avg_position - b.avg_position; });

        if (validStats.length > 8) {
            validStats = validStats.slice(0, 8);
        }

        if (validStats.length === 0) return;

        var labels = validStats.map(function(s) {
            return s.text.length > 20 ? s.text.slice(0, 17) + '...' : s.text;
        });

        var container = canvas.parentElement;
        if (container) {
            container.style.height = '300px';
            container.style.maxHeight = '300px';
            container.style.overflow = 'hidden';
        }

        canvas.style.maxWidth = '100%';
        canvas.style.maxHeight = '280px';

        var rect = container && container.getBoundingClientRect ? container.getBoundingClientRect() : null;
        if (rect && rect.width > 0) {
            canvas.width = rect.width - 20;
            canvas.height = 280;
        } else {
            canvas.width = 500;
            canvas.height = 280;
        }

        if (window.rankingCharts[questionId]) {
            try {
                window.rankingCharts[questionId].destroy();
            } catch (e) {}
        }

        var ctx = canvas.getContext('2d');

        window.rankingCharts[questionId] = new Chart(ctx, {
            type: 'bar',
            data: {
                labels: labels,
                datasets: [{
                    label: 'Средняя позиция',
                    data: validStats.map(function(s) { return s.avg_position; }),
                    backgroundColor: '#0d6efd',
                    borderRadius: 4,
                    barPercentage: 0.7,
                    categoryPercentage: 0.8
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: true,
                plugins: {
                    tooltip: {
                        callbacks: {
                            label: function(ctx) { return 'Средняя позиция: ' + ctx.raw.toFixed(2); }
                        }
                    },
                    legend: {
                        position: 'top',
                        labels: {boxWidth: 12, font: {size: 11}}
                    }
                },
                scales: {
                    y: {
                        reverse: true,
                        title: {display: true, text: 'Позиция', font: {size: 11}},
                        min: 0.5,
                        max: Math.max.apply(null, validStats.map(function(s) { return s.avg_position; })) + 1,
                        ticks: {stepSize: 1, font: {size: 10}}
                    },
                    x: {
                        ticks: {
                            autoSkip: true,
                            maxRotation: 35,
                            minRotation: 35,
                            font: {size: 10}
                        }
                    }
                },
                layout: {
                    padding: {top: 10, bottom: 10, left: 5, right: 5}
                }
            }
        });

        setTimeout(function() {
            if (window.rankingCharts[questionId]) {
                window.rankingCharts[questionId].resize();
                window.rankingCharts[questionId].update();
            }
        }, 100);
    }

    function renderDatetimeChart(questionId, distribution, viewType) {
        var canvas = document.getElementById('chart-datetime-' + questionId);
        if (!canvas) return;

        if (!distribution || !Array.isArray(distribution) || distribution.length === 0) return;

        if (window.datetimeCharts && window.datetimeCharts[questionId]) {
            try {
                window.datetimeCharts[questionId].destroy();
            } catch (e) {}
        }

        window.datetimeCharts = window.datetimeCharts || {};

        var container = canvas.parentElement;
        if (container) {
            var rect = container.getBoundingClientRect();
            if (rect.width > 0 && rect.height > 0) {
                canvas.style.width = '100%';
                canvas.style.height = '100%';
                canvas.width = rect.width;
                canvas.height = rect.height;
            }
        }

        var ctx = canvas.getContext('2d');
        var xAxisTitle = viewType === '2' ? 'Час' : 'Дата';

        try {
            window.datetimeCharts[questionId] = new Chart(ctx, {
                type: 'bar',
                data: {
                    labels: distribution.map(function(d) { return d.date; }),
                    datasets: [{
                        label: 'Количество ответов',
                        data: distribution.map(function(d) { return d.count; }),
                        backgroundColor: '#0d6efd',
                        borderRadius: 4
                    }]
                },
                options: {
                    responsive: true,
                    maintainAspectRatio: true,
                    plugins: {
                        legend: {display: false},
                        tooltip: {callbacks: {label: function(ctx) { return ctx.raw + ' ответов'; }}}
                    },
                    scales: {
                        y: {
                            beginAtZero: true,
                            ticks: {stepSize: 1, precision: 0},
                            title: {display: true, text: 'Количество'}
                        },
                        x: {
                            title: {display: true, text: xAxisTitle},
                            ticks: {autoSkip: true, maxRotation: 45, minRotation: 45}
                        }
                    }
                }
            });

            setTimeout(function() {
                if (window.datetimeCharts[questionId]) {
                    window.datetimeCharts[questionId].resize();
                    window.datetimeCharts[questionId].update();
                }
            }, 100);
        } catch (e) {}
    }

    function initDatetimeChartsAfterRender(maxAttempts) {
        maxAttempts = maxAttempts || 5;
        var attempts = 0;

        function tryInit() {
            attempts++;
            var datetimeCanvases = document.querySelectorAll('[id^="chart-datetime-"]');

            if (datetimeCanvases.length === 0 && attempts < maxAttempts) {
                setTimeout(tryInit, 200);
                return;
            }

            datetimeCanvases.forEach(function(canvas) {
                var questionId = canvas.id.replace('chart-datetime-', '');
                var chartData = window.datetimeChartData && window.datetimeChartData[questionId] ? window.datetimeChartData[questionId] : null;

                if (chartData && chartData.distribution && chartData.distribution.length > 0) {
                    renderDatetimeChart(parseInt(questionId, 10), chartData.distribution, chartData.viewType);
                } else {
                    var distributionAttr = canvas.getAttribute('data-distribution');
                    if (distributionAttr) {
                        try {
                            var distribution = JSON.parse(distributionAttr);
                            if (distribution && distribution.length > 0) {
                                renderDatetimeChart(parseInt(questionId, 10), distribution, '1');
                            }
                        } catch (e) {}
                    }
                }
            });
        }

        tryInit();
    }

    function formatAllDatetimeValues() {
        document.querySelectorAll('.datetime-value').forEach(function(el) {
            var dateStr = el.getAttribute('data-datetime');
            var viewType = el.getAttribute('data-view-type') || '1';
            if (dateStr && dateStr !== 'None' && dateStr !== '—') {
                el.textContent = formatDatetimeValue(dateStr, viewType);
            } else {
                el.textContent = '—';
            }
        });
    }

    function initSentimentCharts(sentimentData) {
        if (!sentimentData || sentimentData.total_texts === 0) return;

        var sentimentChartCtx = document.getElementById('sentimentChart');
        if (sentimentChartCtx && sentimentData.sentiment_distribution) {
            var dist = sentimentData.sentiment_distribution;
            if (window.sentimentMainChart) {
                try { window.sentimentMainChart.destroy(); } catch(e) {}
            }

            window.sentimentMainChart = new Chart(sentimentChartCtx, {
                type: 'doughnut',
                data: {
                    labels: ['Позитивные', 'Нейтральные', 'Негативные'],
                    datasets: [{
                        data: [dist.positive.count, dist.neutral.count, dist.negative.count],
                        backgroundColor: ['#198754', '#6c757d', '#dc3545']
                    }]
                },
                options: {
                    responsive: true,
                    maintainAspectRatio: true,
                    plugins: {
                        legend: {position: 'bottom', labels: {font: {size: 12}}}
                    }
                }
            });
        }

        if (sentimentData.per_question && Array.isArray(sentimentData.per_question)) {
            sentimentData.per_question.forEach(function(qstats, index) {
                var canvasId = 'sentimentPerQChart' + (index + 1);
                var ctx = document.getElementById(canvasId);
                if (ctx && qstats.sentiment_distribution) {
                    var dist = qstats.sentiment_distribution;
                    var chartKey = 'sentimentPerQChart_' + (index + 1);

                    if (window[chartKey]) {
                        try { window[chartKey].destroy(); } catch(e) {}
                    }

                    window[chartKey] = new Chart(ctx, {
                        type: 'pie',
                        data: {
                            labels: ['Позитивные', 'Нейтральные', 'Негативные'],
                            datasets: [{
                                data: [dist.positive.count, dist.neutral.count, dist.negative.count],
                                backgroundColor: ['#198754', '#6c757d', '#dc3545']
                            }]
                        },
                        options: {
                            responsive: true,
                            maintainAspectRatio: true,
                            plugins: {
                                legend: {position: 'bottom', labels: {font: {size: 11}}}
                            }
                        }
                    });
                }
            });
        }
    }

    function updateSentimentCharts(sentimentData) {
        if (!sentimentData || sentimentData.total_texts === 0) return;

        var sentimentChart = Chart.getChart('sentimentChart');
        if (sentimentChart && sentimentData.sentiment_distribution) {
            var dist = sentimentData.sentiment_distribution;
            sentimentChart.data.datasets[0].data = [
                dist.positive.count || 0,
                dist.neutral.count || 0,
                dist.negative.count || 0
            ];
            sentimentChart.update();
        }

        if (sentimentData.per_question && Array.isArray(sentimentData.per_question)) {
            sentimentData.per_question.forEach(function(qstats, index) {
                var chartKey = 'sentimentPerQChart_' + (index + 1);
                var chart = window[chartKey];
                if (chart && qstats.sentiment_distribution) {
                    var dist = qstats.sentiment_distribution;
                    chart.data.datasets[0].data = [
                        dist.positive.count || 0,
                        dist.neutral.count || 0,
                        dist.negative.count || 0
                    ];
                    chart.update();
                }
            });
        }
    }

    function initNumericCharts() {
        var buttons = document.querySelectorAll('.chart-type-btn');
        if (buttons.length === 0) return;

        var processed = new Set();

        function isTabVisible() {
            var descriptiveTab = document.getElementById('descriptive');
            return descriptiveTab ? descriptiveTab.classList.contains('active') : true;
        }

        buttons.forEach(function(btn) {
            if (btn._listener) btn.removeEventListener('click', btn._listener);
            var listener = function(e) {
                var qid = parseInt(this.dataset.questionId, 10);
                var type = this.dataset.type;
                if (qid && type) {
                    renderNumericChart(qid, type);
                    var parent = this.parentElement;
                    if (parent) {
                        Array.from(parent.children).forEach(function(b) {
                            b.classList.remove('active', 'btn-primary');
                            b.classList.add('btn-outline-primary');
                        });
                        this.classList.remove('btn-outline-primary');
                        this.classList.add('active', 'btn-primary');
                    }
                }
            };
            btn.addEventListener('click', listener);
            btn._listener = listener;
        });

        buttons.forEach(function(btn) {
            var qid = parseInt(btn.dataset.questionId, 10);
            if (qid && !processed.has(qid)) {
                processed.add(qid);
                var histBtn = document.querySelector('.chart-type-btn[data-question-id="' + qid + '"][data-type="histogram"]');
                if (histBtn) {
                    histBtn.classList.add('active', 'btn-primary');
                    histBtn.classList.remove('btn-outline-primary');
                }
                setTimeout(function() {
                    if (isTabVisible()) {
                        renderNumericChart(qid, 'histogram');
                    } else {
                        var checkVisibility = setInterval(function() {
                            if (isTabVisible()) {
                                clearInterval(checkVisibility);
                                renderNumericChart(qid, 'histogram');
                            }
                        }, 100);
                        setTimeout(function() { clearInterval(checkVisibility); }, 5000);
                    }
                }, 200);
            }
        });
    }

    function initChoiceCharts() {
        var choiceData = window.choiceChartData || {};
        var keys = Object.keys(choiceData);
        for (var ki = 0; ki < keys.length; ki++) {
            var qid = keys[ki];
            var data = choiceData[qid];
            var btns = document.querySelectorAll('.choice-chart-btn-' + qid);
            btns.forEach(function(btn) {
                if (btn._listener) btn.removeEventListener('click', btn._listener);
                var listener = function(e) {
                    var type = this.dataset.type;
                    renderChoiceChart(parseInt(qid, 10), type, data.distribution, data.total);
                    btns.forEach(function(b) {
                        b.classList.remove('active', 'btn-primary');
                        b.classList.add('btn-outline-primary');
                    });
                    this.classList.remove('btn-outline-primary');
                    this.classList.add('active', 'btn-primary');
                };
                btn.addEventListener('click', listener);
                btn._listener = listener;
            });

            var pieBtn = document.querySelector('.choice-chart-btn-' + qid + '[data-type="pie"]');
            if (pieBtn) {
                pieBtn.classList.add('active', 'btn-primary');
                pieBtn.classList.remove('btn-outline-primary');
            }

            setTimeout(function(q, d) {
                renderChoiceChart(parseInt(q, 10), 'pie', d.distribution, d.total);
            }.bind(null, qid, data), 100);
        }
    }

    function initChoiceChartsAfterRender() {
        var choiceData = window.choiceChartData || {};
        var keys = Object.keys(choiceData);
        for (var ki = 0; ki < keys.length; ki++) {
            var qid = keys[ki];
            var data = choiceData[qid];
            renderChoiceChart(parseInt(qid, 10), 'pie', data.distribution, data.total);

            var btns = document.querySelectorAll('.choice-chart-btn-' + qid);
            btns.forEach(function(btn) {
                if (btn._listener) btn.removeEventListener('click', btn._listener);
                var listener = function(e) {
                    var type = this.dataset.type;
                    renderChoiceChart(parseInt(qid, 10), type, data.distribution, data.total);
                    btns.forEach(function(b) {
                        b.classList.remove('active', 'btn-primary');
                        b.classList.add('btn-outline-primary');
                    });
                    this.classList.remove('btn-outline-primary');
                    this.classList.add('active', 'btn-primary');
                };
                btn.addEventListener('click', listener);
                btn._listener = listener;
            });

            var pieBtn = document.querySelector('.choice-chart-btn-' + qid + '[data-type="pie"]');
            if (pieBtn) {
                pieBtn.classList.add('active', 'btn-primary');
                pieBtn.classList.remove('btn-outline-primary');
            }
        }
    }

    function renderCrossTabVisualization(data) {
        var visualizationDiv = document.getElementById('crossTabVisualization');
        if (!visualizationDiv) return;

        if (data.error) {
            visualizationDiv.innerHTML = '<div class="alert alert-warning">' + data.error + '</div>';
            return;
        }

        var html = '';

        if (data.type === '2d') {
            var q1 = data.questions[0];
            var q2 = data.questions[1];
            var matrix = data.matrix;
            var rowTotals = data.row_totals || {};
            var colTotals = data.col_totals || {};
            var grandTotal = data.grand_total || data.total_respondents;

            var rowVariants = Object.keys(matrix);
            var colVariants = rowVariants.length > 0 ? Object.keys(matrix[rowVariants[0]] || {}) : [];

            html += '<div class="mb-4"><div class="alert alert-info"><i class="bi bi-bar-chart-steps me-2"></i><strong>Анализ взаимосвязи:</strong><br><span class="badge bg-primary me-2">' + escapeHtml(q1.text) + '</span><i class="bi bi-arrow-right-short"></i><span class="badge bg-success">' + escapeHtml(q2.text) + '</span><div class="small text-muted mt-2">Всего респондентов: ' + data.total_respondents + '</div></div></div><div class="mb-3"><div class="btn-group btn-group-sm" role="group"><button type="button" class="btn btn-outline-primary cross-tab-view-btn active" data-view="table"><i class="bi bi-table"></i> Таблица</button><button type="button" class="btn btn-outline-primary cross-tab-view-btn" data-view="stacked"><i class="bi bi-bar-chart-stacked"></i> Столбчатая (с накоплением)</button><button type="button" class="btn btn-outline-primary cross-tab-view-btn" data-view="grouped"><i class="bi bi-bar-chart"></i> Группированная</button></div></div><div id="crossTabVisualizationInner" class="cross-tab-viz-container">';

            html += '<div class="cross-tab-view" id="crossTabTableView"><div class="table-responsive"><table class="table table-bordered table-sm cross-tab-table"><thead class="table-light"><tr><th style="min-width: 150px;">' + escapeHtml(q1.text) + '</th>';
            for (var cvi = 0; cvi < colVariants.length; cvi++) {
                var v = colVariants[cvi];
                html += '<th class="text-center">' + escapeHtml(v.length > 20 ? v.substring(0, 17) + '...' : v) + '</th>';
            }
            html += '<th class="text-center bg-light">Всего</th></tr></thead><tbody>';

            for (var rvi = 0; rvi < rowVariants.length; rvi++) {
                var rowVar = rowVariants[rvi];
                var rowTotal = rowTotals[rowVar] || Object.values(matrix[rowVar] || {}).reduce(function(a, b) { return a + b; }, 0);
                html += '<tr><th class="small">' + escapeHtml(rowVar) + '</th>';

                for (var cvi2 = 0; cvi2 < colVariants.length; cvi2++) {
                    var colVar = colVariants[cvi2];
                    var count = (matrix[rowVar] && matrix[rowVar][colVar]) ? matrix[rowVar][colVar] : 0;
                    var rowPercent = rowTotal > 0 ? ((count / rowTotal) * 100).toFixed(1) : 0;

                    var bgColor = '';
                    if (count > 0) {
                        var maxRowTotal = Math.max.apply(null, Object.values(rowTotals).filter(function(v) { return v > 0; }));
                        var intensity = Math.min(count / Math.max(maxRowTotal, 1), 0.8);
                        bgColor = 'style="background-color: rgba(13, 110, 253, ' + intensity + ');"';
                    }

                    html += '<td class="text-center" ' + bgColor + '><div class="fw-bold">' + count + '</div><small class="text-muted">' + rowPercent + '%</small></td>';
                }
                var rowPercentTotal = grandTotal > 0 ? ((rowTotal / grandTotal) * 100).toFixed(1) : 0;
                html += '<td class="text-center bg-light fw-bold">' + rowTotal + '<br><small>' + rowPercentTotal + '%</small></td></tr>';
            }

            html += '<tr class="table-secondary"><th class="bg-light">Всего</th>';
            for (var cvi3 = 0; cvi3 < colVariants.length; cvi3++) {
                var colVar2 = colVariants[cvi3];
                var colTotal = colTotals[colVar2] || 0;
                var colPercent = grandTotal > 0 ? ((colTotal / grandTotal) * 100).toFixed(1) : 0;
                html += '<td class="text-center fw-bold">' + colTotal + '<br><small>' + colPercent + '%</small></td>';
            }
            html += '<td class="text-center fw-bold">' + grandTotal + '</td></tr>';

            html += '</tbody></table></div><div class="mt-3 small text-muted"><i class="bi bi-info-circle"></i> В ячейках: <strong>число</strong> — количество респондентов, <strong>%</strong> — доля от строки. Чем темнее синий цвет, тем больше респондентов выбрало эту комбинацию.</div></div>';

            html += '<div class="cross-tab-view" id="crossTabStackedView" style="display: none;"><canvas id="crossTabStackedCanvas" style="width: 100%; max-height: 400px;"></canvas></div>';
            html += '<div class="cross-tab-view" id="crossTabGroupedView" style="display: none;"><canvas id="crossTabGroupedCanvas" style="width: 100%; max-height: 400px;"></canvas></div>';

            html += '</div>';

            visualizationDiv.innerHTML = html;

            window.crossTabChartData = {rowVariants: rowVariants, colVariants: colVariants, matrix: matrix, rowTotals: rowTotals};

            setTimeout(function() {
                renderStackedBarChart('crossTabStackedCanvas', rowVariants, colVariants, matrix, rowTotals);
                renderGroupedBarChart('crossTabGroupedCanvas', rowVariants, colVariants, matrix);
            }, 100);

            setupCrossTabViewHandlers();

        } else if (data.type === 'multi') {
            html += '<div class="alert alert-info mb-3"><i class="bi bi-bar-chart-steps me-2"></i><strong>Анализ ' + data.questions.length + ' вопросов</strong><div class="small mt-1">';
            for (var qi = 0; qi < data.questions.length; qi++) {
                var q = data.questions[qi];
                html += (qi + 1) + '. ' + escapeHtml(q.text);
                if (qi < data.questions.length - 1) html += ' → ';
            }
            html += '</div></div><div class="row"><div class="col-md-5"><canvas id="multiCrossTabPieChart" style="max-height: 350px;"></canvas></div><div class="col-md-7"><canvas id="multiCrossTabBarChart" style="max-height: 350px;"></canvas></div></div><div class="table-responsive mt-4"><table class="table table-sm table-striped"><thead class="table-light"><tr><th>Комбинация ответов</th><th class="text-center">Количество</th><th class="text-center">Процент</th><th class="text-center">Визуализация</th></tr></thead><tbody>';

            var maxCount = Math.max.apply(null, data.combinations.map(function(c) { return c.count; }));

            for (var ci = 0; ci < data.combinations.length; ci++) {
                var combo = data.combinations[ci];
                var barWidth = (combo.count / maxCount) * 100;
                html += '<tr><td class="small">' + escapeHtml(combo.label) + '</td><td class="text-center fw-bold">' + combo.count + '</td><td class="text-center">' + combo.percentage + '%</td><td style="width: 150px;"><div class="progress" style="height: 20px;"><div class="progress-bar bg-primary" style="width: ' + barWidth + '%">' + combo.count + '</div></div></td></tr>';
            }

            html += '</tbody></table></div>';

            visualizationDiv.innerHTML = html;

            setTimeout(function() {
                renderMultiDimensionCharts(data);
            }, 100);
        }

        visualizationDiv.style.display = 'block';
    }

    function renderStackedBarChart(canvasId, rowVariants, colVariants, matrix, rowTotals) {
        var canvas = document.getElementById(canvasId);
        if (!canvas) return;

        var ctx = canvas.getContext('2d');

        var datasets = [];
        var colors = ['#0d6efd', '#198754', '#ffc107', '#dc3545', '#0dcaf0', '#d63384', '#6c757d', '#fd7e14'];

        colVariants.forEach(function(colVar, idx) {
            var data = [];
            for (var rvi = 0; rvi < rowVariants.length; rvi++) {
                var rowVar = rowVariants[rvi];
                var count = (matrix[rowVar] && matrix[rowVar][colVar]) ? matrix[rowVar][colVar] : 0;
                data.push(count);
            }
            datasets.push({
                label: colVar.length > 15 ? colVar.substring(0, 12) + '...' : colVar,
                data: data,
                backgroundColor: colors[idx % colors.length],
                stack: 'stack1'
            });
        });

        if (window.stackedChart) try { window.stackedChart.destroy(); } catch (e) {}

        window.stackedChart = new Chart(ctx, {
            type: 'bar',
            data: {
                labels: rowVariants.map(function(v) { return v.length > 20 ? v.substring(0, 17) + '...' : v; }),
                datasets: datasets
            },
            options: {
                responsive: true,
                maintainAspectRatio: true,
                plugins: {
                    legend: {position: 'top', labels: {font: {size: 10}}},
                    tooltip: {callbacks: {label: function(ctx) { return ctx.dataset.label + ': ' + ctx.raw + ' респ.'; }}}
                },
                scales: {
                    x: {title: {display: true, text: 'Варианты первого вопроса'}, ticks: {autoSkip: true, maxRotation: 45}},
                    y: {
                        title: {display: true, text: 'Количество респондентов'},
                        beginAtZero: true,
                        ticks: {stepSize: 1}
                    }
                }
            }
        });
    }

    function renderGroupedBarChart(canvasId, rowVariants, colVariants, matrix) {
        var canvas = document.getElementById(canvasId);
        if (!canvas) return;

        var ctx = canvas.getContext('2d');

        var datasets = [];
        var colors = ['#0d6efd', '#198754', '#ffc107', '#dc3545', '#0dcaf0', '#d63384', '#6c757d', '#fd7e14'];

        colVariants.forEach(function(colVar, idx) {
            var data = [];
            for (var rvi = 0; rvi < rowVariants.length; rvi++) {
                var rowVar = rowVariants[rvi];
                var count = (matrix[rowVar] && matrix[rowVar][colVar]) ? matrix[rowVar][colVar] : 0;
                data.push(count);
            }
            datasets.push({
                label: colVar.length > 15 ? colVar.substring(0, 12) + '...' : colVar,
                data: data,
                backgroundColor: colors[idx % colors.length],
                borderRadius: 4,
                barPercentage: 0.7,
                categoryPercentage: 0.8
            });
        });

        if (window.groupedChart) try { window.groupedChart.destroy(); } catch (e) {}

        window.groupedChart = new Chart(ctx, {
            type: 'bar',
            data: {
                labels: rowVariants.map(function(v) { return v.length > 20 ? v.substring(0, 17) + '...' : v; }),
                datasets: datasets
            },
            options: {
                responsive: true,
                maintainAspectRatio: true,
                plugins: {
                    legend: {position: 'top', labels: {font: {size: 10}}},
                    tooltip: {callbacks: {label: function(ctx) { return ctx.dataset.label + ': ' + ctx.raw + ' респ.'; }}}
                },
                scales: {
                    x: {title: {display: true, text: 'Варианты первого вопроса'}, ticks: {autoSkip: true, maxRotation: 45}},
                    y: {
                        title: {display: true, text: 'Количество респондентов'},
                        beginAtZero: true,
                        ticks: {stepSize: 1}
                    }
                }
            }
        });
    }

    function renderMultiDimensionCharts(data) {
        var labels = data.combinations.map(function(c) {
            var label = c.label;
            if (label.length > 40) label = label.substring(0, 37) + '...';
            return label;
        });
        var values = data.combinations.map(function(c) { return c.count; });
        var percentages = data.combinations.map(function(c) { return c.percentage; });

        var pieCtx = document.getElementById('multiCrossTabPieChart') && document.getElementById('multiCrossTabPieChart').getContext('2d');
        if (pieCtx) {
            if (window.multiPieChart) try { window.multiPieChart.destroy(); } catch (e) {}
            window.multiPieChart = new Chart(pieCtx, {
                type: 'pie',
                data: {
                    labels: labels,
                    datasets: [{
                        data: values,
                        backgroundColor: ['#0d6efd', '#198754', '#ffc107', '#dc3545', '#0dcaf0', '#d63384', '#6c757d', '#fd7e14', '#20c997', '#6610f2']
                    }]
                },
                options: {
                    responsive: true,
                    maintainAspectRatio: true,
                    plugins: {legend: {position: 'right', labels: {font: {size: 9}}}}
                }
            });
        }

        var barCtx = document.getElementById('multiCrossTabBarChart') && document.getElementById('multiCrossTabBarChart').getContext('2d');
        if (barCtx) {
            if (window.multiBarChart) try { window.multiBarChart.destroy(); } catch (e) {}
            window.multiBarChart = new Chart(barCtx, {
                type: 'bar',
                data: {
                    labels: labels,
                    datasets: [{label: 'Количество респондентов', data: values, backgroundColor: '#0d6efd', borderRadius: 4}]
                },
                options: {
                    responsive: true,
                    maintainAspectRatio: true,
                    plugins: {
                        tooltip: {callbacks: {label: function(ctx) { return ctx.raw + ' респ. (' + percentages[ctx.dataIndex] + '%)'; }}}
                    },
                    scales: {
                        y: {beginAtZero: true, ticks: {stepSize: 1}, title: {display: true, text: 'Количество'}},
                        x: {ticks: {autoSkip: true, maxRotation: 45, minRotation: 45}}
                    }
                }
            });
        }
    }

    function setupCrossTabViewHandlers() {
        var btns = document.querySelectorAll('.cross-tab-view-btn');
        btns.forEach(function(btn) {
            btn.removeEventListener('click', window.crossTabViewHandler);
            window.crossTabViewHandler = function() {
                var view = this.dataset.view;
                btns.forEach(function(b) { b.classList.remove('active'); });
                this.classList.add('active');

                var views = ['TableView', 'StackedView', 'GroupedView'];
                views.forEach(function(v) {
                    var el = document.getElementById('crossTab' + v);
                    if (el) el.style.display = 'none';
                });

                var targetId = 'crossTab' + view.charAt(0).toUpperCase() + view.slice(1) + 'View';
                var targetEl = document.getElementById(targetId);
                if (targetEl) targetEl.style.display = 'block';

                if (view === 'stacked') {
                    setTimeout(function() {
                        var canvas = document.getElementById('crossTabStackedCanvas');
                        if (canvas && window.crossTabChartData) {
                            var chart = Chart.getChart(canvas);
                            if (chart) chart.update();
                        }
                    }, 50);
                } else if (view === 'grouped') {
                    setTimeout(function() {
                        var canvas = document.getElementById('crossTabGroupedCanvas');
                        if (canvas && window.crossTabChartData) {
                            var chart = Chart.getChart(canvas);
                            if (chart) chart.update();
                        }
                    }, 50);
                }
            };
            btn.addEventListener('click', window.crossTabViewHandler);
        });
    }

    function loadCrossTabulation(questionIds) {
        var resultsDiv = document.getElementById('crossTabResults');
        var visualizationDiv = document.getElementById('crossTabVisualization');

        if (!questionIds || questionIds.length < 2) {
            if (resultsDiv) resultsDiv.style.display = 'none';
            return;
        }

        if (questionIds.length > 5) {
            alert('Для наглядности рекомендуется выбирать не более 5 вопросов');
            return;
        }

        resultsDiv.style.display = 'block';
        visualizationDiv.innerHTML = '<div class="text-center py-4"><div class="spinner-border text-primary"></div><p class="mt-2">Загрузка данных...</p></div>';

        try {
            var formIdEl = document.querySelector('[data-form-id]');
            var formId = formIdEl ? parseInt(formIdEl.dataset.formId, 10) : window.FORM_ID;
            var params = new URLSearchParams();
            questionIds.forEach(function(id) { params.append('question_ids[]', id); });

            fetch('/analytics/api/cross-tab/' + formId + '/?' + params.toString())
                .then(function(response) { return response.json(); })
                .then(function(data) {
                    if (data.success && data.data) {
                        window.currentCrossTabData = data.data;
                        renderCrossTabVisualization(data.data);
                    } else {
                        visualizationDiv.innerHTML = '<div class="alert alert-danger">' + (data.error || 'Ошибка загрузки данных') + '</div>';
                    }
                })['catch'](function(error) {
                    visualizationDiv.innerHTML = '<div class="alert alert-danger">Ошибка: ' + error.message + '</div>';
                });
        } catch (error) {
            visualizationDiv.innerHTML = '<div class="alert alert-danger">Ошибка: ' + error.message + '</div>';
        }
    }

    function initCrossTabulation() {
        var checkboxes = document.querySelectorAll('.cross-tab-question-checkbox');
        var runBtn = document.getElementById('runCrossTabBtn');
        var clearBtn = document.getElementById('clearCrossTabBtn');

        if (!runBtn) return;

        function getSelectedQuestionIds() {
            var selected = [];
            checkboxes.forEach(function(cb) {
                if (cb.checked) selected.push(cb.value);
            });
            return selected;
        }

        var newRunBtn = runBtn.cloneNode(true);
        var newClearBtn = clearBtn ? clearBtn.cloneNode(true) : null;
        runBtn.parentNode.replaceChild(newRunBtn, runBtn);
        if (clearBtn && newClearBtn) clearBtn.parentNode.replaceChild(newClearBtn, clearBtn);

        newRunBtn.addEventListener('click', function() {
            var selectedIds = getSelectedQuestionIds();
            if (selectedIds.length < 2) {
                alert('Выберите минимум 2 вопроса для анализа');
                return;
            }
            if (selectedIds.length > 5) {
                alert('Для наглядности рекомендуется выбирать не более 5 вопросов');
                return;
            }
            loadCrossTabulation(selectedIds);
        });

        if (newClearBtn) {
            newClearBtn.addEventListener('click', function() {
                checkboxes.forEach(function(cb) { cb.checked = false; });
                var resultsDiv = document.getElementById('crossTabResults');
                if (resultsDiv) resultsDiv.style.display = 'none';
                var visualizationDiv = document.getElementById('crossTabVisualization');
                if (visualizationDiv) visualizationDiv.innerHTML = '';
                if (window.stackedChart) try { window.stackedChart.destroy(); } catch (e) {}
                if (window.groupedChart) try { window.groupedChart.destroy(); } catch (e) {}
                if (window.multiPieChart) try { window.multiPieChart.destroy(); } catch (e) {}
                if (window.multiBarChart) try { window.multiBarChart.destroy(); } catch (e) {}
            });
        }
    }

    function loadRespondentsForSelect(formId) {
        var select = document.getElementById('respondentSelect');
        if (!select) return;

        try {
            fetch('/analytics/api/respondents/' + formId + '/')
                .then(function(response) { return response.json(); })
                .then(function(data) {
                    if (data.success && data.data.length > 0) {
                        window.respondentsData = {};
                        for (var ri = 0; ri < data.data.length; ri++) {
                            var resp = data.data[ri];
                            window.respondentsData[resp.id] = resp;
                        }

                        select.innerHTML = '<option value="all">-- Все респонденты (общая аналитика) --</option>';
                        var addedIds = new Set();
                        for (var ri2 = 0; ri2 < data.data.length; ri2++) {
                            var resp2 = data.data[ri2];
                            if (addedIds.has(resp2.id)) continue;
                            addedIds.add(resp2.id);
                            var option = document.createElement('option');
                            option.value = resp2.id;

                            var label = resp2.display_name || resp2.username;
                            if (!resp2.is_anonymous && resp2.total_attempts > 1) {
                                label += ' (' + resp2.total_attempts + ' попытки)';
                            }
                            if (!resp2.is_anonymous && resp2.email) {
                                label += ' - ' + resp2.email;
                            }
                            if (resp2.is_anonymous && resp2.last_activity) {
                                try {
                                    var date = new Date(resp2.last_activity);
                                    if (!isNaN(date.getTime())) {
                                        label += ' (' + date.toLocaleDateString('ru-RU') + ' ' + date.toLocaleTimeString('ru-RU', {hour: '2-digit', minute: '2-digit'}) + ')';
                                    } else {
                                        label += ' (' + resp2.last_activity + ')';
                                    }
                                } catch (e) {
                                    label += ' (' + resp2.last_activity + ')';
                                }
                            }
                            option.textContent = label;
                            select.appendChild(option);
                        }
                    }
                })['catch'](function(error) {});
        } catch (error) {}
    }

    function updateAttemptSelect(respondentId) {
        var attemptSelect = document.getElementById('attemptSelect');
        var clearBtn = document.getElementById('clearRespondentFilter');

        if (!attemptSelect) return;

        if (!respondentId || respondentId === 'all') {
            attemptSelect.innerHTML = '<option value="all">-- Выберите попытку --</option>';
            attemptSelect.disabled = true;
            if (clearBtn) clearBtn.disabled = false;
            return;
        }

        var respondent = window.respondentsData[respondentId] ? window.respondentsData[respondentId] : null;

        if (respondent && respondent.is_anonymous) {
            attemptSelect.innerHTML = '<option value="all">-- У анонима одна попытка --</option>';
            attemptSelect.disabled = true;
            if (clearBtn) clearBtn.disabled = false;
            return;
        }

        if (!respondent || !respondent.attempts || !respondent.attempts.length) {
            attemptSelect.innerHTML = '<option value="all">-- Нет попыток --</option>';
            attemptSelect.disabled = true;
            if (clearBtn) clearBtn.disabled = false;
            return;
        }

        var options = '<option value="all">-- Все попытки респондента --</option>';
        for (var ai = 0; ai < respondent.attempts.length; ai++) {
            var attempt = respondent.attempts[ai];
            try {
                var date = new Date(attempt.date_created);
                if (!isNaN(date.getTime())) {
                    var dateStr = date.toLocaleString('ru-RU', {
                        day: '2-digit',
                        month: '2-digit',
                        hour: '2-digit',
                        minute: '2-digit'
                    });
                    options += '<option value="' + attempt.attempt_id + '">Попытка ' + attempt.attempt_number + ' - ' + dateStr + ' (' + attempt.percentage + '%)</option>';
                } else {
                    options += '<option value="' + attempt.attempt_id + '">Попытка ' + attempt.attempt_number + '</option>';
                }
            } catch (e) {
                options += '<option value="' + attempt.attempt_id + '">Попытка ' + attempt.attempt_number + '</option>';
            }
        }
        attemptSelect.innerHTML = options;
        attemptSelect.disabled = (respondent.attempts.length <= 1);
        if (clearBtn) clearBtn.disabled = false;
    }

    function loadGeneralDescriptiveAnalytics(formId, retryCount, preserveContext) {
        retryCount = retryCount || 0;
        preserveContext = preserveContext || false;

        var container = document.getElementById('descriptiveQuestionsContainer');
        var attemptSelect = document.getElementById('attemptSelect');
        var respondentSelect = document.getElementById('respondentSelect');
        var clearBtn = document.getElementById('clearRespondentFilter');

        if (!container) return;

        if (!preserveContext) {
            if (retryCount === 0 || container.innerHTML.indexOf('Загрузка') === -1) {
                container.innerHTML = '<div class="text-center py-5"><div class="spinner-border text-primary"></div><p class="mt-3">Загрузка общей аналитики...</p></div>';
            }

            if (attemptSelect) {
                attemptSelect.innerHTML = '<option value="all">-- Выберите попытку --</option>';
                attemptSelect.disabled = true;
            }

            if (respondentSelect) {
                respondentSelect.value = 'all';
            }

            if (clearBtn) clearBtn.disabled = false;
        }

        try {
            var controller = new AbortController();
            var timeoutId = setTimeout(function() { controller.abort(); }, 30000);

            fetch('/analytics/api/descriptive/' + formId + '/', { signal: controller.signal })
                .then(function(response) {
                    clearTimeout(timeoutId);
                    if (!response.ok) throw new Error('HTTP ' + response.status);
                    return response.json();
                })
                .then(function(data) {
                    if (data.success && data.data) {
                        renderGeneralDescriptiveData(data.data, container);
                    } else {
                        throw new Error(data.error || 'Ошибка загрузки данных');
                    }
                })['catch'](function(error) {
                    if (retryCount < 3) {
                        setTimeout(function() {
                            loadGeneralDescriptiveAnalytics(formId, retryCount + 1, preserveContext);
                        }, 1000 * (retryCount + 1));
                    } else {
                        container.innerHTML = '<div class="alert alert-danger">Ошибка загрузки данных: ' + error.message + '</div>';
                    }
                });
        } catch (error) {
            if (retryCount < 3) {
                setTimeout(function() {
                    loadGeneralDescriptiveAnalytics(formId, retryCount + 1, preserveContext);
                }, 1000 * (retryCount + 1));
            } else {
                container.innerHTML = '<div class="alert alert-danger">Ошибка загрузки данных: ' + error.message + '</div>';
            }
        }
    }

    function renderGeneralDescriptiveData(data, container) {
        var questions = data.questions || [];
        var hasPerAttemptAnswers = questions.some(function(q) {
            return q.per_attempt_answers && q.per_attempt_answers.length > 0;
        });

        var html = '';

        for (var qi = 0; qi < questions.length; qi++) {
            var question = questions[qi];
            html += '<div class="card question-card border-0 shadow-sm mb-4" data-question-id="' + question.id + '"><div class="card-header bg-white py-3"><div class="d-flex justify-content-between align-items-center"><div><span class="badge bg-light text-dark me-2">Вопрос ' + question.order + '</span><span class="badge bg-info">' + escapeHtml(question.type_display) + '</span></div><span class="text-muted small">' + question.total_answers + ' ответов</span></div></div><div class="card-body"><h5 class="mb-4">' + escapeHtml(question.text || 'Вопрос без текста') + '</h5>';

            if (question.type === 'text' && question.analysis) {
                var analysis = question.analysis;
                html += '<div class="row"><div class="col-md-4"><div class="border rounded p-3 text-center"><div class="h4 mb-1">' + (analysis.avg_length || 0) + '</div><small class="text-muted">Средняя длина ответа</small></div></div><div class="col-md-4"><div class="border rounded p-3 text-center"><div class="h4 mb-1">' + (analysis.min_length || 0) + '</div><small class="text-muted">Мин. длина</small></div></div><div class="col-md-4"><div class="border rounded p-3 text-center"><div class="h4 mb-1">' + (analysis.max_length || 0) + '</div><small class="text-muted">Макс. длина</small></div></div></div>';
                if (analysis.texts && analysis.texts.length) {
                    html += '<div class="mt-4"><h6 class="text-muted">Примеры ответов:</h6><ul class="list-group list-group-flush">';
                    var maxTexts = Math.min(analysis.texts.length, 5);
                    for (var ti = 0; ti < maxTexts; ti++) {
                        html += '<li class="list-group-item px-0">' + escapeHtml(analysis.texts[ti]) + '</li>';
                    }
                    html += '</ul></div>';
                }
            } else if (question.type === 'choice' && question.analysis) {
                var analysis2 = question.analysis;
                var distribution = analysis2.distribution || [];
                var total = analysis2.total || 0;

                window.choiceChartData = window.choiceChartData || {};
                window.choiceChartData[question.id] = {distribution: distribution, total: total};

                html += '<div class="row"><div class="col-md-6"><canvas id="chart-choice-' + question.id + '"></canvas></div><div class="col-md-6"><div class="btn-group btn-group-sm mb-3 choice-chart-buttons"><button type="button" class="btn btn-outline-primary choice-chart-btn-' + question.id + '" data-type="pie">Круговая</button><button type="button" class="btn btn-outline-primary choice-chart-btn-' + question.id + '" data-type="doughnut">Кольцевая</button><button type="button" class="btn btn-outline-primary choice-chart-btn-' + question.id + '" data-type="bar">Столбчатая</button><button type="button" class="btn btn-outline-primary choice-chart-btn-' + question.id + '" data-type="horizontalBar">Линейчатая</button></div><table class="table table-sm"><thead><tr><th>Вариант</th><th class="text-center">Кол-во</th><th class="text-center">%</th></tr></thead><tbody>';
                for (var di = 0; di < distribution.length; di++) {
                    var item = distribution[di];
                    html += '<tr><td>' + escapeHtml(item.text) + '</td><td class="text-center">' + item.count + '</td><td class="text-center">' + item.percentage + '%</td></tr>';
                }
                html += '</tbody></table></div></div>';
            } else if (question.type === 'numeric' && question.analysis) {
                var analysis3 = question.analysis;

                if (analysis3.values && analysis3.values.length) {
                    html += '<script id="numeric-values-raw-' + question.id + '" type="application/json">' + JSON.stringify(analysis3.values) + '<\/script>';
                    if (analysis3.histogram) {
                        html += '<script id="numeric-hist-' + question.id + '" type="application/json">' + JSON.stringify(analysis3.histogram) + '<\/script>';
                    }
                }

                html += '<div class="row mb-4"><div class="col-md-2"><div class="border rounded p-3 text-center"><div class="h5 mb-1">' + (analysis3.avg || '—') + '</div><small>Среднее</small></div></div><div class="col-md-2"><div class="border rounded p-3 text-center"><div class="h5 mb-1">' + (analysis3.median || '—') + '</div><small>Медиана</small></div></div><div class="col-md-2"><div class="border rounded p-3 text-center"><div class="h5 mb-1">' + (analysis3.min || '—') + '</div><small>Минимум</small></div></div><div class="col-md-2"><div class="border rounded p-3 text-center"><div class="h5 mb-1">' + (analysis3.max || '—') + '</div><small>Максимум</small></div></div>';
                var modes = analysis3.modes || [];
                var modeCount = analysis3.mode_count || 0;
                var hasMode = modes.length > 0 && modeCount > 0;
                
                var modeText = '';
                var modeLabel = 'Мода';
                
                if (hasMode) {
                    if (modes.length === 1) {
                        modeText = modes[0] + ' <span class="badge bg-primary rounded-pill ms-1" style="font-size: 0.6rem;">×' + modeCount + '</span>';
                    } else {
                        modeText = '<span class="small">' + modes.join(', ') + '</span> <span class="badge bg-primary rounded-pill ms-1" style="font-size: 0.6rem;">×' + modeCount + '</span>';
                    }
                    
                    if (modes.length > 1) {
                        modeLabel = 'Мода (' + modes.length + ' моды)';
                    } else if (modeCount > 1) {
                        modeLabel = 'Мода (' + modeCount + ' повтор.)';
                    }
                } else {
                    modeText = '<span class="text-muted">—</span>';
                    modeLabel = 'Мода';
                }
                
                html += '<div class="col-md-2"><div class="border rounded p-3 text-center' + '"><div class="h5 mb-1">' + modeText + '</div><small class="text-muted">' + modeLabel + '</small></div></div>';
                if (analysis3.std) {
                    html += '<div class="col-md-2"><div class="border rounded p-3 text-center"><div class="h5 mb-1">' + analysis3.std + '</div><small>Ст. отклонение</small></div></div>';
                }
                html += '</div><div class="btn-group btn-group-sm mb-3 w-100 flex-wrap" role="group"><button type="button" class="btn btn-outline-primary chart-type-btn" data-question-id="' + question.id + '" data-type="histogram">Столбчатая</button><button type="button" class="btn btn-outline-primary chart-type-btn" data-question-id="' + question.id + '" data-type="line">Линейная</button><button type="button" class="btn btn-outline-primary chart-type-btn" data-question-id="' + question.id + '" data-type="scatter">Точечная</button><button type="button" class="btn btn-outline-primary chart-type-btn" data-question-id="' + question.id + '" data-type="horizontalBar">Линейчатая</button></div><div class="chart-container" style="height: 300px;"><canvas id="chart-numeric-' + question.id + '"></canvas></div>';
            } else if (question.type === 'ranking' && question.analysis) {
                var analysis4 = question.analysis;
                var variantsStats = analysis4.variants_stats || [];

                html += '<h6 class="mb-3">Итоговый рейтинг:</h6>';
                var hasStats = false;
                for (var si = 0; si < variantsStats.length; si++) {
                    if (variantsStats[si].avg_position) {
                        hasStats = true;
                        break;
                    }
                }
                if (hasStats) {
                    html += '<ol class="list-group list-group-numbered mb-4" style="max-height: 250px; overflow-y: auto;">';
                    for (var si2 = 0; si2 < variantsStats.length; si2++) {
                        var stat = variantsStats[si2];
                        if (stat.avg_position) {
                            html += '<li class="list-group-item d-flex justify-content-between align-items-center flex-wrap">' + escapeHtml(stat.text.length > 40 ? stat.text.slice(0, 37) + '...' : stat.text) + '<span class="badge bg-primary rounded-pill">Ср. позиция: ' + stat.avg_position + '</span></li>';
                        }
                    }
                    html += '</ol>';
                    html += '<div class="chart-container" style="height: 300px; max-height: 300px; width: 100%; position: relative; overflow: hidden;"><canvas id="chart-ranking-' + question.id + '" style="max-width: 100%; max-height: 280px;"></canvas></div>';
                    
                    // Сохраняем данные для графика ранжирования
                    window.rankingChartData = window.rankingChartData || {};
                    window.rankingChartData[question.id] = variantsStats;
                    
                    // Используем IIFE для правильного захвата переменных
                    (function(qid, stats) {
                        setTimeout(function() {
                            renderRankingChart(qid, stats);
                        }, 100);
                    })(question.id, variantsStats);
                } else {
                    html += '<p class="text-muted">Нет данных для ранжирования</p>';
                }
            } else if (question.type === 'matrix' && question.analysis) {
                var analysis5 = question.analysis;
                var matrixData = analysis5.matrix_for_display || [];
                var columns = analysis5.columns || [];
                var totalAnswers = analysis5.total_answers || 0;
                var totalResponses = analysis5.total_responses || 0;

                html += '<div class="row"><div class="col-md-12"><p class="text-muted small mb-3">Матричный вопрос — ' + totalAnswers + ' ответов</p>';

                if (matrixData.length > 0 && columns.length > 0) {
                    html += '<div class="table-responsive"><table class="table table-bordered table-sm"><thead class="table-light"><tr><th>Строка / Колонка</th>';
                    for (var ci2 = 0; ci2 < columns.length; ci2++) {
                        var col = columns[ci2];
                        html += '<th class="text-center">' + escapeHtml(col.length > 20 ? col.slice(0, 17) + '...' : col) + '</th>';
                    }
                    html += '</tr></thead><tbody>';

                    for (var ri3 = 0; ri3 < matrixData.length; ri3++) {
                        var rowData = matrixData[ri3];
                        html += '<tr><th class="small">' + escapeHtml(rowData.row.length > 30 ? rowData.row.slice(0, 27) + '...' : rowData.row) + '</th>';
                        for (var ci3 = 0; ci3 < rowData.columns.length; ci3++) {
                            var colData = rowData.columns[ci3];
                            var percentage = colData.percentage || 0;
                            html += '<td class="text-center"><span class="badge bg-primary">' + colData.count + '</span><small class="text-muted d-block">' + percentage + '%</small></td>';
                        }
                        html += '</tr>';
                    }
                    html += '</tbody></table></div>';

                    if (totalResponses > 0) {
                        html += '<div class="alert alert-info mt-3 small"><i class="bi bi-info-circle"></i> Всего заполненных ответов в матрице: ' + totalResponses + ' из ' + totalAnswers + '</div>';
                    }
                } else {
                    html += '<div class="alert alert-light text-center py-3"><i class="bi bi-grid-3x3-gap-fill text-muted"></i><p class="text-muted mb-0 mt-2">Нет данных для отображения матрицы</p></div>';
                }
                html += '</div></div>';
            } else if (question.type === 'datetime' && question.analysis) {
                var analysis6 = question.analysis;

                if (analysis6.distribution && analysis6.distribution.length > 0) {
                    window.datetimeChartData = window.datetimeChartData || {};
                    window.datetimeChartData[question.id] = {
                        distribution: analysis6.distribution,
                        viewType: analysis6.view_type || '1'
                    };
                }

                var minDisplay = formatDatetimeValue(analysis6.min, analysis6.view_type);
                var maxDisplay = formatDatetimeValue(analysis6.max, analysis6.view_type);

                html += '<div class="row"><div class="col-md-12"><div class="row mb-3"><div class="col-md-3"><div class="border rounded p-3 text-center"><div class="h4 mb-1">' + (analysis6.total || 0) + '</div><small class="text-muted">Всего ответов</small></div></div><div class="col-md-3"><div class="border rounded p-3 text-center"><div class="h6 mb-1">' + escapeHtml(minDisplay) + '</div><small class="text-muted">Минимум</small></div></div><div class="col-md-3"><div class="border rounded p-3 text-center"><div class="h6 mb-1">' + escapeHtml(maxDisplay) + '</div><small class="text-muted">Максимум</small></div></div><div class="col-md-3"><div class="border rounded p-3 text-center"><div class="h6 mb-1">' + escapeHtml(analysis6.view_type_name || 'Дата') + '</div><small class="text-muted">Тип поля</small></div></div></div>';

                if (analysis6.distribution && analysis6.distribution.length > 0) {
                    html += '<div class="mt-3"><h6 class="text-muted">Распределение по датам:</h6><div class="chart-container" style="height: 200px;"><canvas id="chart-datetime-' + question.id + '"></canvas></div></div>';
                }
                html += '</div></div>';
            } else if (question.type === 'file' && question.analysis) {
                var analysis7 = question.analysis;
                html += '<div class="row"><div class="col-md-4"><div class="border rounded p-3 text-center"><div class="h4 mb-1">' + (analysis7.upload_rate || 0) + '%</div><small class="text-muted">Загрузили файлы</small></div></div><div class="col-md-4"><div class="border rounded p-3 text-center"><div class="h4 mb-1">' + (analysis7.with_files || 0) + '</div><small class="text-muted">Файлов загружено</small></div></div></div>';
            } else if (question.analysis && question.analysis.no_data) {
                html += '<div class="alert alert-light text-center py-4 mb-0"><i class="bi bi-inbox display-6 text-muted d-block mb-2"></i><p class="text-muted mb-0">' + (question.analysis.message || 'Нет ответов на этот вопрос') + '</p></div>';
            } else {
                html += '<p class="text-muted">Статический текст — не требует анализа ответов</p>';
            }

            if (hasPerAttemptAnswers && question.per_attempt_answers && question.per_attempt_answers.length > 1) {
                html += '<div class="mt-4"><hr class="my-3"><h6 class="text-muted mb-2"><i class="bi bi-table me-1"></i>Ответы по попыткам:</h6><div class="table-responsive"><table class="table table-sm table-bordered"><thead class="table-light"><tr><th style="width: 80px;">Попытка #</th><th style="width: 170px;">Время ответа</th><th>Ответ</th><th style="width: 100px;" class="text-center">Баллы</th></tr></thead><tbody>';

                for (var pai = 0; pai < question.per_attempt_answers.length; pai++) {
                    var pa = question.per_attempt_answers[pai];
                    var answerDisplay = '—';
                    var pointsDisplay = '—';

                    if (pa.value !== null && pa.value !== undefined) {
                        if (typeof pa.value === 'object') {
                            try {
                                answerDisplay = JSON.stringify(pa.value);
                            } catch (e) {
                                answerDisplay = String(pa.value);
                            }
                        } else {
                            answerDisplay = String(pa.value);
                        }
                        if (answerDisplay.length > 80) {
                            answerDisplay = answerDisplay.slice(0, 77) + '...';
                        }
                        answerDisplay = escapeHtml(answerDisplay);
                    }

                    if (question.per_attempt_points && question.per_attempt_points[pa.attempt_id]) {
                        var pointsData = question.per_attempt_points[pa.attempt_id];
                        pointsDisplay = pointsData.earned + '/' + pointsData.max;
                    }

                    var answerTime = '—';
                    if (pa.date) {
                        try {
                            var date = new Date(pa.date);
                            if (!isNaN(date.getTime())) {
                                answerTime = date.toLocaleString('ru-RU', {
                                    day: '2-digit',
                                    month: '2-digit',
                                    hour: '2-digit',
                                    minute: '2-digit'
                                });
                            }
                        } catch (e) {
                            answerTime = pa.date;
                        }
                    }

                    var isFullScore = pointsDisplay !== '—' && parseInt(pointsDisplay.split('/')[0]) === parseInt(pointsDisplay.split('/')[1]);

                    html += '<tr><td class="text-center fw-bold">' + pa.attempt_number + '</td><td class="small">' + escapeHtml(answerTime) + '</td><td class="small">' + (answerDisplay || '—') + '</td><td class="text-center"><span class="badge ' + (isFullScore ? 'bg-success' : 'bg-secondary') + '">' + pointsDisplay + '</span></td></tr>';
                }

                html += '</tbody></table></div></div>';
            }

            html += '</div></div>';
        }

        container.innerHTML = html;

        requestAnimationFrame(function() {
            setTimeout(function() {
                var numericQuestions = document.querySelectorAll('.chart-type-btn');
                if (numericQuestions.length > 0) {
                    initNumericCharts();
                } else {
                    setTimeout(function() {
                        var retryButtons = document.querySelectorAll('.chart-type-btn');
                        if (retryButtons.length > 0) {
                            initNumericCharts();
                        }
                    }, 200);
                }

                if (window.choiceChartData && Object.keys(window.choiceChartData).length > 0) {
                    initChoiceChartsAfterRender();
                } else {
                    var choiceCanvases = document.querySelectorAll('[id^="chart-choice-"]');
                    if (choiceCanvases.length > 0) {
                        choiceCanvases.forEach(function(canvas) {
                            var row = canvas.closest('.row');
                            if (row) {
                                var table = row.querySelector('table');
                                if (table) {
                                    var distribution = [];
                                    var total = 0;
                                    var rows = table.querySelectorAll('tbody tr');
                                    rows.forEach(function(row) {
                                        var cells = row.querySelectorAll('td');
                                        if (cells.length >= 2) {
                                            var text = cells[0] && cells[0].textContent ? cells[0].textContent : '';
                                            var count = parseInt(cells[1] && cells[1].textContent ? cells[1].textContent : 0) || 0;
                                            var percentage = parseFloat(cells[2] && cells[2].textContent ? cells[2].textContent : 0) || 0;
                                            distribution.push({text: text, count: count, percentage: percentage});
                                            total += count;
                                        }
                                    });
                                    if (distribution.length > 0) {
                                        var qid = canvas.id.replace('chart-choice-', '');
                                        if (!window.choiceChartData) window.choiceChartData = {};
                                        window.choiceChartData[qid] = {distribution: distribution, total: total};
                                        renderChoiceChart(parseInt(qid, 10), 'pie', distribution, total);
                                    }
                                }
                            }
                        });
                    }
                }

                if (window.datetimeChartData && Object.keys(window.datetimeChartData).length > 0) {
                    initDatetimeChartsAfterRender();
                }

                var rankingCanvases = document.querySelectorAll('[id^="chart-ranking-"]');
                if (rankingCanvases.length > 0) {
                    rankingCanvases.forEach(function(canvas) {
                        var qid = canvas.id.replace('chart-ranking-', '');
                        if (window.rankingChartData && window.rankingChartData[qid]) {
                            renderRankingChart(parseInt(qid, 10), window.rankingChartData[qid]);
                        } else {
                            var card = canvas.closest('.card');
                            if (card) {
                                var listItems = card.querySelectorAll('.list-group-item');
                                if (listItems.length > 0) {
                                    var variantsStats = [];
                                    listItems.forEach(function(item) {
                                        var textEl = item.querySelector('span:first-child');
                                        var text = textEl ? textEl.textContent.trim() : (item.childNodes[0] && item.childNodes[0].textContent ? item.childNodes[0].textContent.trim() : '');
                                        var badge = item.querySelector('.badge');
                                        var avgPosition = null;
                                        if (badge) {
                                            var match = badge.textContent.match(/[\d.]+/);
                                            if (match) avgPosition = parseFloat(match[0]);
                                        }
                                        if (avgPosition !== null && text) {
                                            variantsStats.push({text: text, avg_position: avgPosition});
                                        }
                                    });
                                    if (variantsStats.length > 0) {
                                        if (!window.rankingChartData) window.rankingChartData = {};
                                        window.rankingChartData[qid] = variantsStats;
                                        renderRankingChart(parseInt(qid, 10), variantsStats);
                                    }
                                }
                            }
                        }
                    });
                }
            }, 100);
        });
    }

    function loadRespondentDescriptiveData(formId, respondentId) {
        var container = document.getElementById('descriptiveQuestionsContainer');
        var attemptSelect = document.getElementById('attemptSelect');
        var clearBtn = document.getElementById('clearRespondentFilter');

        if (!container) return;

        if (clearBtn) clearBtn.disabled = false;

        var respondent = window.respondentsData[respondentId] ? window.respondentsData[respondentId] : null;
        var isAnonymous = respondent && respondent.is_anonymous;

        if (isAnonymous || (respondent && respondent.attempts && respondent.attempts.length === 1)) {
            if (attemptSelect) {
                attemptSelect.disabled = true;
                if (respondent && respondent.attempts && respondent.attempts.length === 1) {
                    attemptSelect.innerHTML = '<option value="all">-- У пользователя одна попытка --</option>';
                } else {
                    attemptSelect.innerHTML = '<option value="all">-- У анонима одна попытка --</option>';
                }
            }
            var attemptId = respondent.attempts[0].attempt_id;
            loadAttemptData(formId, attemptId, isAnonymous);
            return;
        }

        container.innerHTML = '<div class="text-center py-5"><div class="spinner-border text-primary"></div><p class="mt-3">Загрузка данных...</p></div>';

        try {
            var url = '/analytics/api/descriptive/respondent/' + formId + '/' + encodeURIComponent(respondentId) + '/';
            fetch(url)
                .then(function(response) { return response.json(); })
                .then(function(data) {
                    if (data.success) {
                        renderRespondentDescriptiveData(data.data, container, respondentId);

                        if (attemptSelect && respondent && respondent.attempts && respondent.attempts.length > 1) {
                            var options = '<option value="all">-- Все попытки респондента --</option>';
                            for (var ai = 0; ai < respondent.attempts.length; ai++) {
                                var attempt = respondent.attempts[ai];
                                var date = new Date(attempt.date_created);
                                var dateStr = date.toLocaleString('ru-RU', {
                                    day: '2-digit',
                                    month: '2-digit',
                                    hour: '2-digit',
                                    minute: '2-digit'
                                });
                                options += '<option value="' + attempt.attempt_id + '">Попытка ' + attempt.attempt_number + ' - ' + dateStr + ' (' + attempt.percentage + '%)</option>';
                            }
                            attemptSelect.innerHTML = options;
                            attemptSelect.disabled = false;
                        } else if (attemptSelect) {
                            attemptSelect.disabled = true;
                            if (respondent && respondent.attempts && respondent.attempts.length === 1) {
                                attemptSelect.innerHTML = '<option value="all">-- У пользователя одна попытка --</option>';
                            } else {
                                attemptSelect.innerHTML = '<option value="all">-- Нет попыток --</option>';
                            }
                        }
                    } else {
                        container.innerHTML = '<div class="alert alert-danger">' + (data.error || 'Ошибка') + '</div>';
                    }
                })['catch'](function(error) {
                    container.innerHTML = '<div class="alert alert-danger">Ошибка: ' + error.message + '</div>';
                });
        } catch (error) {
            container.innerHTML = '<div class="alert alert-danger">Ошибка: ' + error.message + '</div>';
        }
    }

    function renderRespondentDescriptiveData(data, container, respondentId) {
        var questions = data.questions || [];

        if (!questions.length) {
            container.innerHTML = '<div class="alert alert-info">У этого респондента нет ответов</div>';
            return;
        }

        var hasPerAttemptAnswers = questions.some(function(q) {
            return q.per_attempt_answers && q.per_attempt_answers.length > 0;
        });
        var respondentName = data.username || 'Респондент';
        var isAnonymous = data.is_anonymous || false;
        var totalAttempts = data.total_attempts || 1;

        var html = '';

        html += '<div class="alert alert-info mb-4"><div class="d-flex justify-content-between align-items-center flex-wrap"><div><i class="bi bi-person-circle me-2"></i><strong>' + escapeHtml(respondentName) + '</strong>' + (isAnonymous ? '<span class="badge bg-secondary ms-2">Аноним</span>' : '') + '</div><div><span class="badge bg-primary">' + totalAttempts + ' ' + declension(totalAttempts, 'попытка', 'попытки', 'попыток') + '</span></div></div></div>';

        for (var qi = 0; qi < questions.length; qi++) {
            var question = questions[qi];
            html += '<div class="card question-card border-0 shadow-sm mb-4" data-question-id="' + question.id + '"><div class="card-header bg-white py-3"><div class="d-flex justify-content-between align-items-center"><div><span class="badge bg-light text-dark me-2">Вопрос ' + question.order + '</span><span class="badge bg-info">' + escapeHtml(question.type_display) + '</span></div><span class="text-muted small">' + question.total_answers + ' ответов</span></div></div><div class="card-body"><h5 class="mb-4">' + escapeHtml(question.text || 'Вопрос без текста') + '</h5>';

            if (question.type === 'text' && question.analysis) {
                var analysis = question.analysis;
                html += '<div class="row"><div class="col-md-4"><div class="border rounded p-3 text-center"><div class="h4 mb-1">' + (analysis.avg_length || 0) + '</div><small class="text-muted">Средняя длина ответа</small></div></div><div class="col-md-4"><div class="border rounded p-3 text-center"><div class="h4 mb-1">' + (analysis.min_length || 0) + '</div><small class="text-muted">Мин. длина</small></div></div><div class="col-md-4"><div class="border rounded p-3 text-center"><div class="h4 mb-1">' + (analysis.max_length || 0) + '</div><small class="text-muted">Макс. длина</small></div></div></div>';
                if (analysis.texts && analysis.texts.length) {
                    html += '<div class="mt-4"><h6 class="text-muted">Примеры ответов:</h6><ul class="list-group list-group-flush">';
                    var maxTexts = Math.min(analysis.texts.length, 5);
                    for (var ti = 0; ti < maxTexts; ti++) {
                        html += '<li class="list-group-item px-0">' + escapeHtml(analysis.texts[ti]) + '</li>';
                    }
                    html += '</ul></div>';
                }
            } else if (question.type === 'choice' && question.analysis) {
                var analysis2 = question.analysis;
                var distribution = analysis2.distribution || [];
                var total = analysis2.total || 0;

                window.choiceChartData = window.choiceChartData || {};
                window.choiceChartData[question.id] = {distribution: distribution, total: total};

                html += '<div class="row"><div class="col-md-6"><canvas id="chart-choice-' + question.id + '"></canvas></div><div class="col-md-6"><div class="btn-group btn-group-sm mb-3 choice-chart-buttons"><button type="button" class="btn btn-outline-primary choice-chart-btn-' + question.id + '" data-type="pie">Круговая</button><button type="button" class="btn btn-outline-primary choice-chart-btn-' + question.id + '" data-type="doughnut">Кольцевая</button><button type="button" class="btn btn-outline-primary choice-chart-btn-' + question.id + '" data-type="bar">Столбчатая</button><button type="button" class="btn btn-outline-primary choice-chart-btn-' + question.id + '" data-type="horizontalBar">Линейчатая</button></div><table class="table table-sm"><thead><tr><th>Вариант</th><th class="text-center">Кол-во</th><th class="text-center">%</th></tr></thead><tbody>';
                for (var di = 0; di < distribution.length; di++) {
                    var item = distribution[di];
                    html += '<tr><td>' + escapeHtml(item.text) + '</td><td class="text-center">' + item.count + '</td><td class="text-center">' + item.percentage + '%</td></tr>';
                }
                html += '</tbody></table></div></div>';
            } else if (question.type === 'numeric' && question.analysis) {
                var analysis3 = question.analysis;

                if (analysis3.values && analysis3.values.length) {
                    html += '<script id="numeric-values-raw-' + question.id + '" type="application/json">' + JSON.stringify(analysis3.values) + '<\/script>';
                    if (analysis3.histogram) {
                        html += '<script id="numeric-hist-' + question.id + '" type="application/json">' + JSON.stringify(analysis3.histogram) + '<\/script>';
                    }
                }

                html += '<div class="row mb-4"><div class="col-md-2"><div class="border rounded p-3 text-center"><div class="h5 mb-1">' + (analysis3.avg || '—') + '</div><small>Среднее</small></div></div><div class="col-md-2"><div class="border rounded p-3 text-center"><div class="h5 mb-1">' + (analysis3.median || '—') + '</div><small>Медиана</small></div></div><div class="col-md-2"><div class="border rounded p-3 text-center"><div class="h5 mb-1">' + (analysis3.min || '—') + '</div><small>Минимум</small></div></div><div class="col-md-2"><div class="border rounded p-3 text-center"><div class="h5 mb-1">' + (analysis3.max || '—') + '</div><small>Максимум</small></div></div>';
                var modes = analysis3.modes || [];
                var modeCount = analysis3.mode_count || 0;
                var hasMode = modes.length > 0 && modeCount > 0;
                
                var modeText = '';
                var modeLabel = 'Мода';
                
                if (hasMode) {
                    if (modes.length === 1) {
                        modeText = modes[0] + ' <span class="badge bg-primary rounded-pill ms-1" style="font-size: 0.6rem;">×' + modeCount + '</span>';
                    } else {
                        modeText = '<span class="small">' + modes.join(', ') + '</span> <span class="badge bg-primary rounded-pill ms-1" style="font-size: 0.6rem;">×' + modeCount + '</span>';
                    }
                    
                    if (modes.length > 1) {
                        modeLabel = 'Мода (' + modes.length + ' моды)';
                    } else if (modeCount > 1) {
                        modeLabel = 'Мода (' + modeCount + ' повтор.)';
                    }
                } else {
                    modeText = '<span class="text-muted">—</span>';
                    modeLabel = 'Мода';
                }
                
                html += '<div class="col-md-2"><div class="border rounded p-3 text-center' + '"><div class="h5 mb-1">' + modeText + '</div><small class="text-muted">' + modeLabel + '</small></div></div>';
                if (analysis3.std) {
                    html += '<div class="col-md-2"><div class="border rounded p-3 text-center"><div class="h5 mb-1">' + analysis3.std + '</div><small>Ст. отклонение</small></div></div>';
                }
                html += '</div><div class="btn-group btn-group-sm mb-3 w-100 flex-wrap" role="group"><button type="button" class="btn btn-outline-primary chart-type-btn" data-question-id="' + question.id + '" data-type="histogram">Столбчатая</button><button type="button" class="btn btn-outline-primary chart-type-btn" data-question-id="' + question.id + '" data-type="line">Линейная</button><button type="button" class="btn btn-outline-primary chart-type-btn" data-question-id="' + question.id + '" data-type="scatter">Точечная</button><button type="button" class="btn btn-outline-primary chart-type-btn" data-question-id="' + question.id + '" data-type="horizontalBar">Линейчатая</button></div><div class="chart-container" style="height: 300px;"><canvas id="chart-numeric-' + question.id + '"></canvas></div>';
            } else if (question.type === 'ranking' && question.analysis) {
                var analysis4 = question.analysis;
                var variantsStats = analysis4.variants_stats || [];

                html += '<h6 class="mb-3">Итоговый рейтинг:</h6>';
                var hasStats = false;
                for (var si = 0; si < variantsStats.length; si++) {
                    if (variantsStats[si].avg_position) {
                        hasStats = true;
                        break;
                    }
                }
                if (hasStats) {
                    html += '<ol class="list-group list-group-numbered mb-4" style="max-height: 250px; overflow-y: auto;">';
                    for (var si2 = 0; si2 < variantsStats.length; si2++) {
                        var stat = variantsStats[si2];
                        if (stat.avg_position) {
                            html += '<li class="list-group-item d-flex justify-content-between align-items-center flex-wrap">' + escapeHtml(stat.text.length > 40 ? stat.text.slice(0, 37) + '...' : stat.text) + '<span class="badge bg-primary rounded-pill">Ср. позиция: ' + stat.avg_position + '</span></li>';
                        }
                    }
                    html += '</ol>';
                    html += '<div class="chart-container" style="height: 300px; max-height: 300px; width: 100%; position: relative; overflow: hidden;"><canvas id="chart-ranking-' + question.id + '" style="max-width: 100%; max-height: 280px;"></canvas></div>';
                    
                    window.rankingChartData = window.rankingChartData || {};
                    window.rankingChartData[question.id] = variantsStats;
                    
                    (function(qid, stats) {
                        setTimeout(function() {
                            renderRankingChart(qid, stats);
                        }, 100);
                    })(question.id, variantsStats);
                } else {
                    html += '<p class="text-muted">Нет данных для ранжирования</p>';
                }
            } else if (question.type === 'matrix' && question.analysis) {
                var analysis5 = question.analysis;
                var matrixData = analysis5.matrix_for_display || [];
                var columns = analysis5.columns || [];
                var totalAnswers = analysis5.total_answers || 0;
                var totalResponses = analysis5.total_responses || 0;

                html += '<div class="row"><div class="col-md-12"><p class="text-muted small mb-3">Матричный вопрос — ' + totalAnswers + ' ответов</p>';

                if (matrixData.length > 0 && columns.length > 0) {
                    html += '<div class="table-responsive"><table class="table table-bordered table-sm"><thead class="table-light"><tr><th>Строка / Колонка</th>';
                    for (var ci2 = 0; ci2 < columns.length; ci2++) {
                        var col = columns[ci2];
                        html += '<th class="text-center">' + escapeHtml(col.length > 20 ? col.slice(0, 17) + '...' : col) + '</th>';
                    }
                    html += '</tr></thead><tbody>';

                    for (var ri3 = 0; ri3 < matrixData.length; ri3++) {
                        var rowData = matrixData[ri3];
                        html += '<tr><th class="small">' + escapeHtml(rowData.row.length > 30 ? rowData.row.slice(0, 27) + '...' : rowData.row) + '</th>';
                        for (var ci3 = 0; ci3 < rowData.columns.length; ci3++) {
                            var colData = rowData.columns[ci3];
                            var percentage = colData.percentage || 0;
                            html += '<td class="text-center"><span class="badge bg-primary">' + colData.count + '</span><small class="text-muted d-block">' + percentage + '%</small></td>';
                        }
                        html += '</tr>';
                    }
                    html += '</tbody></table></div>';

                    if (totalResponses > 0) {
                        html += '<div class="alert alert-info mt-3 small"><i class="bi bi-info-circle"></i> Всего заполненных ответов в матрице: ' + totalResponses + ' из ' + totalAnswers + '</div>';
                    }
                } else {
                    html += '<div class="alert alert-light text-center py-3"><i class="bi bi-grid-3x3-gap-fill text-muted"></i><p class="text-muted mb-0 mt-2">Нет данных для отображения матрицы</p></div>';
                }
                html += '</div></div>';
            } else if (question.type === 'datetime' && question.analysis) {
                var analysis6 = question.analysis;

                if (analysis6.distribution && analysis6.distribution.length > 0) {
                    window.datetimeChartData = window.datetimeChartData || {};
                    window.datetimeChartData[question.id] = {
                        distribution: analysis6.distribution,
                        viewType: analysis6.view_type || '1'
                    };
                }

                var minDisplay = formatDatetimeValue(analysis6.min, analysis6.view_type);
                var maxDisplay = formatDatetimeValue(analysis6.max, analysis6.view_type);

                html += '<div class="row"><div class="col-md-12"><div class="row mb-3"><div class="col-md-3"><div class="border rounded p-3 text-center"><div class="h4 mb-1">' + (analysis6.total || 0) + '</div><small class="text-muted">Всего ответов</small></div></div><div class="col-md-3"><div class="border rounded p-3 text-center"><div class="h6 mb-1">' + escapeHtml(minDisplay) + '</div><small class="text-muted">Минимум</small></div></div><div class="col-md-3"><div class="border rounded p-3 text-center"><div class="h6 mb-1">' + escapeHtml(maxDisplay) + '</div><small class="text-muted">Максимум</small></div></div><div class="col-md-3"><div class="border rounded p-3 text-center"><div class="h6 mb-1">' + escapeHtml(analysis6.view_type_name || 'Дата') + '</div><small class="text-muted">Тип поля</small></div></div></div>';

                if (analysis6.distribution && analysis6.distribution.length > 0) {
                    html += '<div class="mt-3"><h6 class="text-muted">Распределение по датам:</h6><div class="chart-container" style="height: 200px;"><canvas id="chart-datetime-' + question.id + '"></canvas></div></div>';
                }
                html += '</div></div>';
            } else if (question.type === 'file' && question.analysis) {
                var analysis7 = question.analysis;
                html += '<div class="row"><div class="col-md-4"><div class="border rounded p-3 text-center"><div class="h4 mb-1">' + (analysis7.upload_rate || 0) + '%</div><small class="text-muted">Загрузили файлы</small></div></div><div class="col-md-4"><div class="border rounded p-3 text-center"><div class="h4 mb-1">' + (analysis7.with_files || 0) + '</div><small class="text-muted">Файлов загружено</small></div></div></div>';
            } else if (question.analysis && question.analysis.no_data) {
                html += '<div class="alert alert-light text-center py-4 mb-0"><i class="bi bi-inbox display-6 text-muted d-block mb-2"></i><p class="text-muted mb-0">' + (question.analysis.message || 'Нет ответов на этот вопрос') + '</p></div>';
            } else {
                html += '<p class="text-muted">Статический текст — не требует анализа ответов</p>';
            }

            if (hasPerAttemptAnswers && question.per_attempt_answers && question.per_attempt_answers.length > 1) {
                html += '<div class="mt-4"><hr class="my-3"><h6 class="text-muted mb-2"><i class="bi bi-table me-1"></i>Ответы по попыткам:</h6><div class="table-responsive"><table class="table table-sm table-bordered"><thead class="table-light"><tr><th style="width: 80px;">Попытка #</th><th style="width: 170px;">Время ответа</th><th>Ответ</th><th style="width: 100px;" class="text-center">Баллы</th></tr></thead><tbody>';

                for (var pai = 0; pai < question.per_attempt_answers.length; pai++) {
                    var pa = question.per_attempt_answers[pai];
                    var answerDisplay = '—';
                    var pointsDisplay = '—';

                    if (pa.value !== null && pa.value !== undefined) {
                        if (typeof pa.value === 'object') {
                            try {
                                answerDisplay = JSON.stringify(pa.value);
                            } catch (e) {
                                answerDisplay = String(pa.value);
                            }
                        } else {
                            answerDisplay = String(pa.value);
                        }
                        if (answerDisplay.length > 80) {
                            answerDisplay = answerDisplay.slice(0, 77) + '...';
                        }
                        answerDisplay = escapeHtml(answerDisplay);
                    }

                    if (question.per_attempt_points && question.per_attempt_points[pa.attempt_id]) {
                        var pointsData = question.per_attempt_points[pa.attempt_id];
                        pointsDisplay = pointsData.earned + '/' + pointsData.max;
                    }

                    var answerTime = '—';
                    if (pa.date) {
                        try {
                            var date = new Date(pa.date);
                            if (!isNaN(date.getTime())) {
                                answerTime = date.toLocaleString('ru-RU', {
                                    day: '2-digit',
                                    month: '2-digit',
                                    hour: '2-digit',
                                    minute: '2-digit'
                                });
                            }
                        } catch (e) {
                            answerTime = pa.date;
                        }
                    }

                    var isFullScore = pointsDisplay !== '—' && parseInt(pointsDisplay.split('/')[0]) === parseInt(pointsDisplay.split('/')[1]);

                    html += '<tr><td class="text-center fw-bold">' + pa.attempt_number + '</td><td class="small">' + escapeHtml(answerTime) + '</td><td class="small">' + (answerDisplay || '—') + '</td><td class="text-center"><span class="badge ' + (isFullScore ? 'bg-success' : 'bg-secondary') + '">' + pointsDisplay + '</span></td></tr>';
                }

                html += '</tbody></table></div></div>';
            }

            html += '</div></div>';
        }

        container.innerHTML = html;

        requestAnimationFrame(function() {
            setTimeout(function() {
                var numericQuestions = document.querySelectorAll('.chart-type-btn');
                if (numericQuestions.length > 0) {
                    initNumericCharts();
                }
                if (window.choiceChartData && Object.keys(window.choiceChartData).length > 0) {
                    initChoiceChartsAfterRender();
                }
                if (window.datetimeChartData && Object.keys(window.datetimeChartData).length > 0) {
                    initDatetimeChartsAfterRender();
                }
            }, 100);
        });
    }

    function loadAttemptData(formId, attemptId, isAnonymous) {
        isAnonymous = isAnonymous || false;

        var container = document.getElementById('descriptiveQuestionsContainer');
        var attemptSelect = document.getElementById('attemptSelect');
        var clearBtn = document.getElementById('clearRespondentFilter');

        if (!container) return;

        if (clearBtn) clearBtn.disabled = false;

        container.innerHTML = '<div class="text-center py-5"><div class="spinner-border text-primary"></div><p class="mt-3">Загрузка попытки...</p></div>';

        try {
            fetch('/analytics/api/attempt/' + formId + '/' + attemptId + '/')
                .then(function(response) { return response.json(); })
                .then(function(data) {
                    if (data.success) {
                        var date = new Date(data.data.date_created);
                        var attemptDate = '—';
                        if (!isNaN(date.getTime())) {
                            attemptDate = date.toLocaleString('ru-RU', {
                                day: '2-digit',
                                month: '2-digit',
                                year: 'numeric',
                                hour: '2-digit',
                                minute: '2-digit'
                            });
                        } else {
                            attemptDate = data.data.date_created || '—';
                        }

                        var username = data.data.username || 'Аноним';
                        if (isAnonymous) {
                            username = 'Аноним (попытка #' + attemptId + ')';
                        }

                        var html = '<div class="alert alert-info mb-4"><div class="d-flex justify-content-between align-items-center flex-wrap"><div><i class="bi bi-person-circle me-2"></i><strong>' + escapeHtml(username) + '</strong></div><div><i class="bi bi-calendar3 me-1"></i>' + escapeHtml(attemptDate) + '</div><div><span class="badge ' + (data.data.percentage >= 70 ? 'bg-success' : (data.data.percentage >= 40 ? 'bg-warning' : 'bg-danger')) + '">' + data.data.percentage + '% (' + data.data.total_score + '/' + data.data.max_score + ' баллов)</span></div></div></div>';

                        for (var ai = 0; ai < data.data.answers.length; ai++) {
                            var a = data.data.answers[ai];
                            var answerDisplay = a.answer_raw || '(нет ответа)';
                            var pointsDisplay = a.points !== undefined && a.max_points > 0 ? a.points + '/' + a.max_points : '—';
                            var isFullScore = pointsDisplay !== '—' && parseInt(pointsDisplay.split('/')[0]) === parseInt(pointsDisplay.split('/')[1]);

                            var answerTime = '—';
                            if (a.date_created) {
                                try {
                                    var ansDate = new Date(a.date_created);
                                    if (!isNaN(ansDate.getTime())) {
                                        answerTime = ansDate.toLocaleString('ru-RU', {
                                            day: '2-digit',
                                            month: '2-digit',
                                            hour: '2-digit',
                                            minute: '2-digit'
                                        });
                                    }
                                } catch (e) {
                                    answerTime = a.date_created;
                                }
                            }

                            var isHtmlAnswer = a.question_type === 'matrix' || a.question_type === 'ranking';

                            if (a.question_type === 'file') {
                                answerDisplay = '<i class="bi bi-file-earmark me-1"></i> Файл загружен';
                            } else if (a.question_type === 'matrix' && !isHtmlAnswer) {
                                answerDisplay = '<i class="bi bi-grid-3x3-gap me-1"></i> Матричный ответ';
                            } else if (a.question_type === 'ranking' && !isHtmlAnswer) {
                                answerDisplay = '<i class="bi bi-sort-down me-1"></i> Ранжирование';
                            } else if (a.question_type === 'choice' && a.answer_raw && a.answer_raw.indexOf(',') > -1) {
                                var choices = a.answer_raw.split(',');
                                answerDisplay = '<ul class="mb-0 ps-3">';
                                for (var ci = 0; ci < choices.length; ci++) {
                                    answerDisplay += '<li>' + escapeHtml(choices[ci].trim()) + '</li>';
                                }
                                answerDisplay += '</ul>';
                            } else if (!isHtmlAnswer && answerDisplay && answerDisplay.length > 100) {
                                answerDisplay = escapeHtml(answerDisplay.slice(0, 100)) + '...';
                            } else if (!isHtmlAnswer) {
                                answerDisplay = escapeHtml(answerDisplay);
                            }

                            html += '<div class="card question-card border-0 shadow-sm mb-4" data-question-id="' + a.question_id + '"><div class="card-header bg-white py-3"><div class="d-flex justify-content-between align-items-center"><div><span class="badge bg-light text-dark me-2">Вопрос ' + a.question_order + '</span><span class="badge bg-info">' + escapeHtml(a.question_type_display) + '</span></div><div class="text-muted small"><i class="bi bi-clock-history me-1"></i>' + escapeHtml(answerTime) + '</div></div></div><div class="card-body"><h5 class="mb-4">' + escapeHtml(a.question_text) + '</h5><div class="row"><div class="col-md-8"><div class="border rounded p-3 bg-light"><small class="text-muted">Ответ:</small><div class="mt-1 ' + (isHtmlAnswer ? 'answer-html-content' : '') + '">' + answerDisplay + '</div></div></div><div class="col-md-4"><div class="border rounded p-3 text-center ' + (isFullScore ? 'bg-success bg-opacity-10' : 'bg-secondary bg-opacity-10') + '"><small class="text-muted">Баллы:</small><div class="h4 mb-0 ' + (isFullScore ? 'text-success' : 'text-secondary') + '">' + pointsDisplay + '</div></div></div></div></div></div>';
                        }

                        container.innerHTML = html;

                        if (isAnonymous && attemptSelect) {
                            attemptSelect.disabled = true;
                            attemptSelect.innerHTML = '<option value="all">-- У анонима одна попытка --</option>';
                        }
                    } else {
                        container.innerHTML = '<div class="alert alert-danger">' + (data.error || 'Ошибка загрузки данных') + '</div>';
                    }
                })['catch'](function(error) {
                    container.innerHTML = '<div class="alert alert-danger">Ошибка: ' + error.message + '</div>';
                });
        } catch (error) {
            container.innerHTML = '<div class="alert alert-danger">Ошибка: ' + error.message + '</div>';
        }
    }

    var StickyAutoRefreshManager = function(formId, defaultInterval) {
        this.formId = formId;
        this.refreshInterval = defaultInterval || 30000;
        this.timer = null;
        this.countdownTimer = null;
        this.isRefreshing = false;
        this.enabled = true;
        this.lastAttemptsCount = null;
        this.countdown = 0;
        this.lastUpdateTime = null;

        this.currentRespondentId = 'all';
        this.currentAttemptId = 'all';
        this.isAnonymous = false;
        this.isAttemptSelected = false;
        this.isRespondentSelected = false;

        this.panel = document.getElementById('autoRefreshPanel');
        this.refreshBtn = document.getElementById('autoRefreshBtn');
        this.indicator = document.getElementById('refreshIndicator');
        this.statusText = document.getElementById('refreshStatusText');
        this.countdownSpan = document.getElementById('refreshCountdown');
        this.toggleCheckbox = document.getElementById('autoRefreshToggle');
        this.refreshNowBtn = document.getElementById('refreshNowBtn');
        this.lastUpdateSpan = document.getElementById('lastUpdateTime');
        this.toast = null;
        this.sentimentData = null;

        this.loadSettings();
        this.init();
    };

    StickyAutoRefreshManager.prototype.loadSettings = function() {
        var saved = localStorage.getItem('analytics_auto_refresh_v2');
        if (saved) {
            try {
                var settings = JSON.parse(saved);
                this.enabled = settings.enabled !== false;
                this.refreshInterval = settings.interval || 30000;
            } catch (e) {}
        }
    };

    StickyAutoRefreshManager.prototype.saveSettings = function() {
        localStorage.setItem('analytics_auto_refresh_v2', JSON.stringify({
            enabled: this.enabled,
            interval: this.refreshInterval
        }));
    };

    StickyAutoRefreshManager.prototype.init = function() {
        var toastEl = document.getElementById('newAnswersToast');
        if (toastEl) {
            this.toast = new bootstrap.Toast(toastEl, {
                autohide: true,
                delay: 5000
            });
        }

        this.updateUI();
        this.initScrollTracking();

        if (this.toggleCheckbox) {
            this.toggleCheckbox.addEventListener('change', function(e) {
                this.setEnabled(e.target.checked);
            }.bind(this));
        }

        if (this.refreshNowBtn) {
            this.refreshNowBtn.addEventListener('click', function(e) {
                e.preventDefault();
                this.refreshAllData();
            }.bind(this));
        }

        document.querySelectorAll('.refresh-interval-item').forEach(function(item) {
            item.addEventListener('click', function(e) {
                e.preventDefault();
                var interval = parseInt(item.dataset.interval, 10);
                if (!isNaN(interval)) {
                    this.setInterval(interval);
                }
            }.bind(this));
        }.bind(this));

        this.getCurrentAttemptsCount().then(function(counts) {
            this.lastAttemptsCount = counts;
        }.bind(this));

        if (this.enabled) {
            this.start();
        }

        this.updateLastUpdateTime();
    };

    StickyAutoRefreshManager.prototype.initScrollTracking = function() {
        var cachedFooter = null;
        var rafId = null;
        var lastPosition = null;
        var lastScrollY = window.scrollY;

        var getFooter = function() {
            if (!cachedFooter) {
                cachedFooter = document.querySelector('footer') ||
                    document.querySelector('.footer, .site-footer, .page-footer, [role="contentinfo"]');
            }
            return cachedFooter;
        }.bind(this);

        var getDynamicSpacing = function() {
            var width = window.innerWidth;
            var height = window.innerHeight;
            var spacing = -40;
            if (width <= 480) spacing = 25;
            else if (width <= 768) spacing = 22;
            else if (width >= 1921) spacing = 35;
            if (height > 1080) spacing += 10;
            return spacing;
        }.bind(this);

        var updatePanelPosition = function() {
            if (!this.panel) return;
            var footer = getFooter();
            if (!footer) {
                if (this.panel.classList.contains('near-footer')) {
                    this.panel.classList.remove('near-footer');
                    this.panel.style.bottom = '';
                    lastPosition = null;
                }
                return;
            }

            var footerRect = footer.getBoundingClientRect();
            var windowHeight = window.innerHeight;
            var panelHeight = this.panel.offsetHeight;
            var spacing = getDynamicSpacing();
            var threshold = 50;

            if (footerRect.top < windowHeight - threshold) {
                var targetBottom = windowHeight - footerRect.top + spacing;
                var maxBottom = windowHeight - panelHeight - 10;
                var finalBottom = Math.min(targetBottom, maxBottom);

                if (lastPosition === null || Math.abs(lastPosition - finalBottom) > 2) {
                    lastPosition = finalBottom;
                    this.panel.classList.add('near-footer');
                    this.panel.style.bottom = finalBottom + 'px';
                }
            } else {
                if (this.panel.classList.contains('near-footer')) {
                    this.panel.classList.remove('near-footer');
                    this.panel.style.bottom = '';
                    lastPosition = null;
                }
            }
        }.bind(this);

        var onScrollOrResize = function() {
            var currentScrollY = window.scrollY;
            if (Math.abs(currentScrollY - lastScrollY) < 5 && lastPosition !== null) {
                lastScrollY = currentScrollY;
                return;
            }
            lastScrollY = currentScrollY;

            if (rafId) {
                cancelAnimationFrame(rafId);
            }
            rafId = requestAnimationFrame(function() {
                updatePanelPosition();
                rafId = null;
            });
        }.bind(this);

        window.addEventListener('scroll', onScrollOrResize, {passive: true});
        window.addEventListener('resize', onScrollOrResize);

        if (window.MutationObserver) {
            var observer = new MutationObserver(function() {
                cachedFooter = null;
                updatePanelPosition();
            });
            observer.observe(document.body, {childList: true, subtree: true});
        }

        var images = document.querySelectorAll('img');
        images.forEach(function(img) {
            if (img.complete) return;
            img.addEventListener('load', function() {
                setTimeout(updatePanelPosition, 100);
            });
        });
    };

    StickyAutoRefreshManager.prototype.updateUI = function() {
        if (this.toggleCheckbox) {
            this.toggleCheckbox.checked = this.enabled;
        }
        if (this.statusText) {
            this.statusText.textContent = this.enabled ? 'Авто' : 'Ручной';
        }
        if (this.refreshBtn) {
            this.refreshBtn.classList.toggle('active', this.enabled);
        }
        document.querySelectorAll('.refresh-interval-item').forEach(function(item) {
            var interval = parseInt(item.dataset.interval, 10);
            item.classList.toggle('active', interval === this.refreshInterval);
        }.bind(this));
    };

    StickyAutoRefreshManager.prototype.updateLastUpdateTime = function() {
        if (this.lastUpdateSpan) {
            var now = new Date();
            var timeStr = now.toLocaleTimeString('ru-RU', {
                hour: '2-digit',
                minute: '2-digit',
                second: '2-digit'
            });
            this.lastUpdateSpan.textContent = 'Последнее: ' + timeStr;
        }
        this.lastUpdateTime = Date.now();
    };

    StickyAutoRefreshManager.prototype.setEnabled = function(enabled) {
        this.enabled = enabled;
        this.saveSettings();
        this.updateUI();
        if (enabled) {
            this.start();
        } else {
            this.stop();
        }
    };

    StickyAutoRefreshManager.prototype.setInterval = function(interval) {
        this.refreshInterval = interval;
        this.saveSettings();
        this.updateUI();
        if (this.enabled) {
            this.stop();
            this.start();
        }
    };

    StickyAutoRefreshManager.prototype.start = function() {
        if (this.timer) clearTimeout(this.timer);
        if (this.countdownTimer) clearInterval(this.countdownTimer);

        this.countdown = Math.floor(this.refreshInterval / 1000);
        this.updateCountdownDisplay();

        this.countdownTimer = setInterval(function() {
            if (!document.hidden && this.enabled && !this.isRefreshing) {
                this.countdown--;
                this.updateCountdownDisplay();
                if (this.countdown <= 0) {
                    this.countdown = Math.floor(this.refreshInterval / 1000);
                    this.refreshAllData();
                }
            }
        }.bind(this), 1000);

        this.timer = setTimeout(function() {
            if (!document.hidden && this.enabled) {
                this.refreshAllData();
            }
        }.bind(this), this.refreshInterval);
    };

    StickyAutoRefreshManager.prototype.stop = function() {
        if (this.timer) {
            clearTimeout(this.timer);
            this.timer = null;
        }
        if (this.countdownTimer) {
            clearInterval(this.countdownTimer);
            this.countdownTimer = null;
        }
        this.countdownSpan.textContent = '';
    };

    StickyAutoRefreshManager.prototype.updateCountdownDisplay = function() {
        if (this.countdownSpan && this.enabled && !this.isRefreshing) {
            this.countdownSpan.textContent = this.countdown + 'с';
        } else if (this.countdownSpan && !this.enabled) {
            this.countdownSpan.textContent = '—';
        } else if (this.countdownSpan && this.isRefreshing) {
            this.countdownSpan.textContent = '...';
        }
    };

    StickyAutoRefreshManager.prototype.showRefreshing = function() {
        this.isRefreshing = true;
        if (this.indicator) this.indicator.classList.add('refreshing');
        if (this.refreshBtn) this.refreshBtn.classList.add('btn-refreshing');
        this.updateCountdownDisplay();
    };

    StickyAutoRefreshManager.prototype.hideRefreshing = function() {
        this.isRefreshing = false;
        if (this.indicator) this.indicator.classList.remove('refreshing');
        if (this.refreshBtn) this.refreshBtn.classList.remove('btn-refreshing');
        this.countdown = Math.floor(this.refreshInterval / 1000);
        this.updateCountdownDisplay();
    };

    StickyAutoRefreshManager.prototype.getCurrentFilters = function() {
        var respondentSelect = document.getElementById('respondentSelect');
        var attemptSelect = document.getElementById('attemptSelect');

        this.currentRespondentId = respondentSelect ? respondentSelect.value : 'all';
        this.currentAttemptId = attemptSelect ? attemptSelect.value : 'all';

        this.isRespondentSelected = this.currentRespondentId !== 'all';
        this.isAttemptSelected = this.currentAttemptId !== 'all' &&
            this.currentAttemptId.indexOf('--') === -1 &&
            this.currentAttemptId !== '-- Выберите попытку --';

        if (this.isRespondentSelected) {
            var respondent = window.respondentsData ? window.respondentsData[this.currentRespondentId] : null;
            this.isAnonymous = respondent ? respondent.is_anonymous : false;
        } else {
            this.isAnonymous = false;
        }

        return {
            respondentId: this.currentRespondentId,
            attemptId: this.currentAttemptId,
            isAnonymous: this.isAnonymous,
            isRespondentSelected: this.isRespondentSelected,
            isAttemptSelected: this.isAttemptSelected
        };
    };

    StickyAutoRefreshManager.prototype.getCurrentAttemptsCount = function() {
        try {
            return fetch('/analytics/api/basic/' + this.formId + '/')
                .then(function(response) { return response.json(); })
                .then(function(data) {
                    if (data.success && data.data) {
                        return {
                            total: data.data.total_respondents || 0,
                            completed: data.data.completed_respondents || 0
                        };
                    }
                    return null;
                })['catch'](function() { return null; });
        } catch (e) {
            return Promise.resolve(null);
        }
    };

    StickyAutoRefreshManager.prototype.refreshAllData = function() {
        if (this.isRefreshing) return;
        this.showRefreshing();

        try {
            var filters = this.getCurrentFilters();
            var savedRespondentId = filters.respondentId;
            var savedAttemptId = filters.attemptId;
            var savedIsAnonymous = filters.isAnonymous;
            var savedIsRespondentSelected = filters.isRespondentSelected;
            var savedIsAttemptSelected = filters.isAttemptSelected;

            Promise.all([
                fetch('/analytics/api/basic/' + this.formId + '/').then(function(r) { return r.json(); }),
                fetch('/analytics/api/descriptive/' + this.formId + '/').then(function(r) { return r.json(); }),
                fetch('/analytics/api/diagnostic/' + this.formId + '/').then(function(r) { return r.json(); }),
                fetch('/analytics/api/sentiment/' + this.formId + '/').then(function(r) { return r.json(); }),
                fetch('/analytics/api/respondents/' + this.formId + '/').then(function(r) { return r.json(); })
            ]).then(function(results) {
                var basicData = results[0];
                var descriptiveData = results[1];
                var diagnosticData = results[2];
                var sentimentData = results[3];
                var respondentsDataFresh = results[4];

                if (respondentsDataFresh.success) {
                    window.respondentsData = {};
                    for (var ri = 0; ri < respondentsDataFresh.data.length; ri++) {
                        var resp = respondentsDataFresh.data[ri];
                        window.respondentsData[resp.id] = resp;
                    }
                    this.updateRespondentSelect(respondentsDataFresh.data, savedRespondentId);
                }

                if (basicData.success) {
                    this.updateBasicMetrics(basicData.data);
                }

                if (diagnosticData.success) {
                    this.updateDiagnosticMetrics(diagnosticData.data);
                }

                if (sentimentData.success) {
                    this.sentimentData = sentimentData.data;
                    this.updateSentimentMetrics(sentimentData.data);
                    updateSentimentCharts(sentimentData.data);
                }

                if (descriptiveData.success) {
                    if (savedIsRespondentSelected) {
                        var respondent = window.respondentsData[savedRespondentId] ? window.respondentsData[savedRespondentId] : null;
                        if (respondent) {
                            if (respondent.is_anonymous) {
                                if (respondent.attempts && respondent.attempts.length > 0) {
                                    loadAttemptData(this.formId, respondent.attempts[0].attempt_id, true);
                                }
                            } else {
                                if (savedIsAttemptSelected) {
                                    loadAttemptData(this.formId, savedAttemptId, false);
                                } else if (respondent.attempts && respondent.attempts.length === 1) {
                                    loadAttemptData(this.formId, respondent.attempts[0].attempt_id, false);
                                } else if (respondent.attempts && respondent.attempts.length > 1) {
                                    loadRespondentDescriptiveData(this.formId, savedRespondentId);
                                } else {
                                    var container = document.getElementById('descriptiveQuestionsContainer');
                                    if (container) {
                                        container.innerHTML = '<div class="alert alert-warning">У этого респондента нет завершённых попыток</div>';
                                    }
                                }
                            }
                        } else {
                            var container = document.getElementById('descriptiveQuestionsContainer');
                            if (container && descriptiveData.data) {
                                renderGeneralDescriptiveData(descriptiveData.data, container);
                            }
                        }
                    } else {
                        var container = document.getElementById('descriptiveQuestionsContainer');
                        if (container && descriptiveData.data) {
                            renderGeneralDescriptiveData(descriptiveData.data, container);
                        }
                    }
                }

                this.refreshCharts();
                this.updateLastUpdateTime();

            }.bind(this))['catch'](function(e) {
                this.showToast('Ошибка обновления данных', 'danger');
            }.bind(this))['finally'](function() {
                this.hideRefreshing();
            }.bind(this));
        } catch (e) {
            this.showToast('Ошибка обновления данных', 'danger');
            this.hideRefreshing();
        }
    };

    StickyAutoRefreshManager.prototype.updateRespondentSelect = function(respondentsList, selectedId) {
        var select = document.getElementById('respondentSelect');
        if (!select) return;

        var currentValue = selectedId || select.value;

        var newHtml = '<option value="all">-- Все респонденты (общая аналитика) --</option>';
        var addedIds = new Set();

        for (var ri = 0; ri < respondentsList.length; ri++) {
            var resp = respondentsList[ri];
            if (addedIds.has(resp.id)) continue;
            addedIds.add(resp.id);

            var label = resp.display_name || resp.username;

            if (!resp.is_anonymous && resp.total_attempts > 1) {
                label += ' (' + resp.total_attempts + ' попытки)';
            }

            if (!resp.is_anonymous && resp.email) {
                label += ' - ' + resp.email;
            }

            if (resp.is_anonymous && resp.last_activity) {
                try {
                    var date = new Date(resp.last_activity);
                    if (!isNaN(date.getTime())) {
                        label += ' (' + date.toLocaleDateString('ru-RU') + ' ' + date.toLocaleTimeString('ru-RU', {hour: '2-digit', minute: '2-digit'}) + ')';
                    }
                } catch (e) {
                    label += ' (' + resp.last_activity + ')';
                }
            }

            newHtml += '<option value="' + resp.id + '">' + escapeHtml(label) + '</option>';
        }

        select.innerHTML = newHtml;

        var found = false;
        for (var oi = 0; oi < select.options.length; oi++) {
            if (select.options[oi].value === currentValue) {
                found = true;
                break;
            }
        }

        if (found && currentValue !== 'all') {
            select.value = currentValue;
            var respondent = respondentsList.filter(function(r) { return r.id === currentValue; })[0];
            if (respondent) {
                updateAttemptSelect(currentValue);
            }
        } else {
            select.value = 'all';
            var attemptSelect = document.getElementById('attemptSelect');
            if (attemptSelect) {
                attemptSelect.innerHTML = '<option value="all">-- Выберите попытку --</option>';
                attemptSelect.disabled = true;
            }
        }
    };

    StickyAutoRefreshManager.prototype.updateBasicMetrics = function(data) {
        var totalRespondentsEl = document.querySelector('#basic .metric-value.text-primary');
        if (totalRespondentsEl) {
            var oldValue = parseInt(totalRespondentsEl.textContent, 10) || 0;
            var newValue = data.total_respondents || 0;
            totalRespondentsEl.textContent = newValue;
            if (newValue > oldValue && oldValue > 0) {
                var diff = newValue - oldValue;
                this.showToast(diff + ' ' + declension(diff, 'новый ответ', 'новых ответа', 'новых ответов') + '!', 'success');
            }
        }

        var completedRespondentsEl = document.querySelector('#basic .metric-value.text-success');
        if (completedRespondentsEl) {
            completedRespondentsEl.textContent = data.completed_respondents || 0;
        }

        var completionRateEl = document.querySelector('#basic .metric-value.text-info');
        if (completionRateEl) {
            completionRateEl.textContent = (data.completion_rate || 0) + '%';
        }

        var avgTimeEl = document.querySelector('#basic .metric-value.text-warning');
        if (avgTimeEl && data.avg_time_formatted) {
            avgTimeEl.textContent = data.avg_time_formatted;
        } else if (avgTimeEl) {
            avgTimeEl.textContent = 'Н/Д';
        }

        var firstAnswerEl = document.querySelector('#basic table tbody tr:first-child td:last-child');
        var lastAnswerEl = document.querySelector('#basic table tbody tr:nth-child(2) td:last-child');

        if (firstAnswerEl && data.first_answer_date) {
            var date = new Date(data.first_answer_date);
            firstAnswerEl.textContent = date.toLocaleString('ru-RU');
        }

        if (lastAnswerEl && data.last_answer_date) {
            var date = new Date(data.last_answer_date);
            lastAnswerEl.textContent = date.toLocaleString('ru-RU');
        }
    };

    StickyAutoRefreshManager.prototype.updateDiagnosticMetrics = function(data) {
        var correlationsTable = document.querySelector('#diagnostic .table tbody');
        if (correlationsTable && data.correlations && data.correlations.length > 0) {
            var html = '';
            for (var ci = 0; ci < data.correlations.length; ci++) {
                var corr = data.correlations[ci];
                var bgColor = getCorrelationColor(corr.coefficient);
                html += '<tr><td class="small">' + escapeHtml(corr.question_1.text.substring(0, 40)) + (corr.question_1.text.length > 40 ? '...' : '') + '</td><td class="small">' + escapeHtml(corr.question_2.text.substring(0, 40)) + (corr.question_2.text.length > 40 ? '...' : '') + '</td><td class="text-center" style="background-color: ' + bgColor + ';"><span class="badge bg-dark">' + corr.coefficient + '</span></td><td class="small">' + corr.strength + '</td><td class="text-center">' + corr.sample_size + '</td></tr>';
            }
            correlationsTable.innerHTML = html;
        }

        if (data.test_results && data.test_results.total_questions > 0) {
            this.updateTestResults(data.test_results);
        }

        if (data.time_analysis) {
            this.updateTimeAnalysis(data.time_analysis);
        }
    };

    StickyAutoRefreshManager.prototype.updateTestResults = function(testResults) {
        var avgScoreEl = document.querySelector('#diagnostic .test-results-card .h3.text-primary');
        if (avgScoreEl) {
            avgScoreEl.textContent = (testResults.avg_score || 0) + ' / ' + (testResults.max_score || 0);
        }

        var avgPercentEl = document.querySelector('#diagnostic .test-results-card .h3.text-success');
        if (avgPercentEl) {
            avgPercentEl.textContent = (testResults.avg_percentage || 0) + '%';
        }

        var tableBody = document.querySelector('#diagnostic .test-results-table tbody');
        if (tableBody && testResults.question_stats) {
            var html = '';
            for (var qi = 0; qi < testResults.question_stats.length; qi++) {
                var stat = testResults.question_stats[qi];
                var barClass = stat.correct_percentage >= 70 ? 'bg-success' : (stat.correct_percentage >= 40 ? 'bg-warning' : 'bg-danger');
                html += '<tr><td class="small">' + stat.order + '. ' + escapeHtml(stat.text.substring(0, 60)) + (stat.text.length > 60 ? '...' : '') + '</td><td class="text-center"><span class="badge bg-secondary">' + stat.max_points + '</span></td><td class="text-center"><span class="fw-bold">' + stat.avg_points + '</span><small class="text-muted d-block">(' + stat.points_percentage + '%)</small></td><td class="text-center"><span class="text-success fw-bold">' + stat.correct_count + '</span><small class="text-muted">из ' + stat.total_attempts + '</small></td><td class="text-center"><span class="text-danger fw-bold">' + stat.wrong_count + '</span><small class="text-muted">из ' + stat.total_attempts + '</small></td><td class="text-center"><div class="progress w-100" style="height: 10px;"><div class="progress-bar ' + barClass + '" style="width: ' + stat.correct_percentage + '%"></div></div><span class="mt-1 small fw-bold">' + stat.correct_percentage + '%</span></td></tr>';
            }
            tableBody.innerHTML = html;
        }
    };

    StickyAutoRefreshManager.prototype.updateTimeAnalysis = function(timeAnalysis) {
        var avgTimeEl = document.querySelector('#diagnostic .time-analysis-card .metric-value');
        if (avgTimeEl) {
            avgTimeEl.textContent = (timeAnalysis.avg_time || 0) + ' сек.';
        }
    };

    StickyAutoRefreshManager.prototype.updateSentimentMetrics = function(data) {
        if (data.total_texts === 0) return;

        var totalTextsEl = document.querySelector('#sentiment .metric-value.text-primary');
        if (totalTextsEl) {
            totalTextsEl.textContent = data.total_texts;
        }

        var avgSentimentEl = document.querySelector('#sentiment .metric-value');
        if (avgSentimentEl && data.avg_sentiment !== undefined) {
            avgSentimentEl.textContent = data.avg_sentiment;
            avgSentimentEl.className = 'metric-value ' + (data.avg_sentiment >= 0.2 ? 'text-success' : (data.avg_sentiment <= -0.2 ? 'text-danger' : 'text-secondary'));
        }

        if (data.sentiment_distribution) {
            var posBar = document.querySelector('#sentiment .progress-bar.bg-success');
            if (posBar) posBar.style.width = (data.sentiment_distribution.positive.percentage || 0) + '%';

            var neutralBar = document.querySelector('#sentiment .progress-bar.bg-secondary');
            if (neutralBar) neutralBar.style.width = (data.sentiment_distribution.neutral.percentage || 0) + '%';

            var negBar = document.querySelector('#sentiment .progress-bar.bg-danger');
            if (negBar) negBar.style.width = (data.sentiment_distribution.negative.percentage || 0) + '%';

            var posText = document.querySelector('#sentiment .sentiment-positive + span');
            if (posText) {
                posText.textContent = (data.sentiment_distribution.positive.count || 0) + ' (' + (data.sentiment_distribution.positive.percentage || 0) + '%)';
            }

            var neutralText = document.querySelector('#sentiment .sentiment-neutral + span');
            if (neutralText) {
                neutralText.textContent = (data.sentiment_distribution.neutral.count || 0) + ' (' + (data.sentiment_distribution.neutral.percentage || 0) + '%)';
            }

            var negText = document.querySelector('#sentiment .sentiment-negative + span');
            if (negText) {
                negText.textContent = (data.sentiment_distribution.negative.count || 0) + ' (' + (data.sentiment_distribution.negative.percentage || 0) + '%)';
            }
        }

        updateSentimentCharts(data);
    };

    StickyAutoRefreshManager.prototype.refreshCharts = function() {
        var activeButtons = document.querySelectorAll('.chart-type-btn.active');
        activeButtons.forEach(function(btn) {
            var qid = parseInt(btn.dataset.questionId, 10);
            var type = btn.dataset.type;
            if (qid && type && typeof renderNumericChart === 'function') {
                renderNumericChart(qid, type);
            }
        });

        if (window.choiceCharts) {
            Object.keys(window.choiceCharts).forEach(function(key) {
                if (window.choiceCharts[key]) {
                    try { window.choiceCharts[key].update(); } catch (e) {}
                }
            });
        }

        if (window.rankingCharts) {
            Object.keys(window.rankingCharts).forEach(function(key) {
                if (window.rankingCharts[key]) {
                    try { window.rankingCharts[key].update(); } catch (e) {}
                }
            });
        }

        if (window.datetimeChartData && Object.keys(window.datetimeChartData).length > 0) {
            if (typeof initDatetimeChartsAfterRender === 'function') {
                initDatetimeChartsAfterRender();
            }
        }

        if (this.sentimentData) {
            updateSentimentCharts(this.sentimentData);
        }
    };

    StickyAutoRefreshManager.prototype.showToast = function(message, type) {
        type = type || 'success';
        var toastEl = document.getElementById('newAnswersToast');
        if (!toastEl) return;

        var messageSpan = document.getElementById('toastNewCount');
        if (messageSpan) {
            messageSpan.textContent = message;
        }

        toastEl.className = 'toast align-items-center text-white border-0 position-fixed bg-' + (type === 'success' ? 'primary' : (type === 'danger' ? 'danger' : 'warning'));

        if (this.toast) {
            this.toast.show();
        }
    };

    document.addEventListener('DOMContentLoaded', function() {
        var formIdEl = document.querySelector('[data-form-id]');
        var formId = formIdEl ? parseInt(formIdEl.dataset.formId, 10) : window.FORM_ID;

        if (!formId) return;

        window.FORM_ID = formId;

        setTimeout(function() {
            window.autoRefreshManager = new StickyAutoRefreshManager(formId, 30000);
            window.renderGeneralDescriptiveData = renderGeneralDescriptiveData;
            window.renderNumericChart = renderNumericChart;
            window.initDatetimeChartsAfterRender = initDatetimeChartsAfterRender;
            window.initSentimentCharts = initSentimentCharts;
            window.updateSentimentCharts = updateSentimentCharts;
        }, 1000);

        loadRespondentsForSelect(formId);

        var respondentSelect = document.getElementById('respondentSelect');
        var attemptSelect = document.getElementById('attemptSelect');
        var clearFilterBtn = document.getElementById('clearRespondentFilter');

        if (respondentSelect) {
            respondentSelect.addEventListener('change', function() {
                var selectedValue = this.value;
                if (selectedValue === 'all') {
                    loadGeneralDescriptiveAnalytics(formId, 0, false);
                } else {
                    var selectedRespondent = window.respondentsData[selectedValue] ? window.respondentsData[selectedValue] : null;
                    if (selectedRespondent) {
                        var attemptCount = selectedRespondent.attempts ? selectedRespondent.attempts.length : 0;

                        if (selectedRespondent.is_anonymous || attemptCount === 1) {
                            if (attemptSelect) {
                                attemptSelect.disabled = true;
                                attemptSelect.innerHTML = '<option value="all">-- Одна попытка --</option>';
                            }
                            if (selectedRespondent.attempts && selectedRespondent.attempts.length > 0) {
                                loadAttemptData(formId, selectedRespondent.attempts[0].attempt_id, selectedRespondent.is_anonymous);
                            } else {
                                loadRespondentDescriptiveData(formId, selectedValue);
                            }
                        } else {
                            updateAttemptSelect(selectedValue);
                            loadRespondentDescriptiveData(formId, selectedValue);
                        }
                    } else {
                        loadRespondentDescriptiveData(formId, selectedValue);
                    }
                }
            });
        }

        if (attemptSelect) {
            attemptSelect.addEventListener('change', function() {
                var selected = this.value;
                var respondentId = respondentSelect ? respondentSelect.value : null;
                var respondent = window.respondentsData[respondentId] ? window.respondentsData[respondentId] : null;

                if (respondent && respondent.is_anonymous) {
                    this.disabled = true;
                    return;
                }

                if (selected === 'all') {
                    if (respondentId && respondentId !== 'all') {
                        loadRespondentDescriptiveData(formId, respondentId);
                    } else {
                        loadGeneralDescriptiveAnalytics(formId);
                    }
                } else {
                    loadAttemptData(formId, selected, false);
                }
            });
        }

        if (clearFilterBtn) {
            clearFilterBtn.addEventListener('click', function() {
                var respondentSelect = document.getElementById('respondentSelect');
                if (respondentSelect) respondentSelect.value = 'all';
                loadGeneralDescriptiveAnalytics(formId, 0, false);
            });
        }

        formatAllDatetimeValues();

        initCrossTabulation();

        setTimeout(function() {
            initNumericCharts();
            initChoiceCharts();
            if (window.datetimeChartData && Object.keys(window.datetimeChartData).length > 0) {
                initDatetimeChartsAfterRender();
            }

            if (window.SENTIMENT_DATA && window.SENTIMENT_DATA.total_texts > 0) {
                initSentimentCharts(window.SENTIMENT_DATA);
            }
        }, 300);

        var tabs = document.querySelectorAll('#analyticsTabs button');
        tabs.forEach(function(tab) {
            tab.addEventListener('shown.bs.tab', function(event) {
                setTimeout(function() {
                    Object.keys(window.numericCharts).forEach(function(key) {
                        if (window.numericCharts[key]) {
                            try {
                                var canvas = document.getElementById('chart-numeric-' + key);
                                if (canvas && canvas.parentElement) {
                                    var rect = canvas.parentElement.getBoundingClientRect();
                                    if (rect.width > 0 && rect.height > 0) {
                                        canvas.width = rect.width;
                                        canvas.height = rect.height;
                                    }
                                }
                                window.numericCharts[key].resize();
                                window.numericCharts[key].update();
                            } catch (e) {}
                        }
                    });

                    Object.keys(window.choiceCharts).forEach(function(key) {
                        if (window.choiceCharts[key]) {
                            try {
                                window.choiceCharts[key].resize();
                                window.choiceCharts[key].update();
                            } catch (e) {}
                        }
                    });

                    Object.keys(window.rankingCharts).forEach(function(key) {
                        if (window.rankingCharts[key]) {
                            try {
                                window.rankingCharts[key].resize();
                                window.rankingCharts[key].update();
                            } catch (e) {}
                        }
                    });

                    if (window.datetimeChartData && Object.keys(window.datetimeChartData).length > 0) {
                        initDatetimeChartsAfterRender();
                    }

                    var targetId = event.target.getAttribute('data-bs-target');
                    if (targetId === '#sentiment' && window.autoRefreshManager && window.autoRefreshManager.sentimentData) {
                        updateSentimentCharts(window.autoRefreshManager.sentimentData);
                    }
                }, 150);
            });
        });

        setTimeout(function() {
            loadGeneralDescriptiveAnalytics(formId);
        }, 500);
    });

})();