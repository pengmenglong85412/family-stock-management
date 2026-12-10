/* 家庭物资智能管理系统 - 全局交互与轻量图表 */
(function () {
    'use strict';

    /* ---------- Toast ---------- */
    function ensureToastContainer() {
        var box = document.getElementById('toastContainer');
        if (!box) {
            box = document.createElement('div');
            box.id = 'toastContainer';
            box.className = 'toast-container';
            document.body.appendChild(box);
        }
        return box;
    }

    window.showToast = function (message, type) {
        if (!message) return;
        var box = ensureToastContainer();
        var toast = document.createElement('div');
        toast.className = 'toast toast-' + (type || 'info');
        toast.textContent = message;
        box.appendChild(toast);
        setTimeout(function () { toast.classList.add('toast-hide'); }, 2600);
        setTimeout(function () { if (toast.parentNode) toast.parentNode.removeChild(toast); }, 3100);
    };

    /* ---------- SVG 图表 ---------- */
    var NS = 'http://www.w3.org/2000/svg';
    var COLORS = { primary: '#2f7a62', blue: '#4a7fd4', warning: '#c98a2e', danger: '#c94f5f' };

    function svgEl(name, attrs) {
        var el = document.createElementNS(NS, name);
        for (var k in attrs) {
            if (Object.prototype.hasOwnProperty.call(attrs, k)) el.setAttribute(k, attrs[k]);
        }
        return el;
    }

    function fmt(v) {
        if (v === null || v === undefined || isNaN(v)) return '0';
        var n = Number(v);
        if (Math.abs(n) >= 1000) return n.toFixed(0);
        if (Math.abs(n - Math.round(n)) < 0.001) return String(Math.round(n));
        return n.toFixed(2).replace(/0+$/, '').replace(/\.$/, '');
    }

    function drawAxes(svg, box, maxVal, labels, showEvery) {
        var ticks = 4;
        for (var i = 0; i <= ticks; i++) {
            var y = box.top + box.height - (box.height * i / ticks);
            svg.appendChild(svgEl('line', {
                x1: box.left, y1: y, x2: box.left + box.width, y2: y,
                stroke: '#eef1f5', 'stroke-width': 1
            }));
            var val = maxVal * i / ticks;
            var t = svgEl('text', {
                x: box.left - 8, y: y + 3.5, 'text-anchor': 'end',
                'font-size': 10, fill: '#98a2b3'
            });
            t.textContent = fmt(val);
            svg.appendChild(t);
        }
        var step = Math.max(1, Math.ceil(labels.length / (showEvery || 8)));
        labels.forEach(function (lab, idx) {
            if (idx % step !== 0 && idx !== labels.length - 1) return;
            var x = box.left + (labels.length === 1 ? box.width / 2 : box.width * idx / (labels.length - 1));
            var tx = svgEl('text', {
                x: x, y: box.top + box.height + 16, 'text-anchor': 'middle',
                'font-size': 10, fill: '#98a2b3'
            });
            tx.textContent = lab;
            svg.appendChild(tx);
        });
    }

    window.renderBarChart = function (container, labels, values, opts) {
        if (!container) return;
        opts = opts || {};
        container.innerHTML = '';
        if (!labels || !labels.length) {
            container.innerHTML = '<div class="chart-empty">暂无数据</div>';
            return;
        }
        var W = 720, H = opts.height || 250;
        var box = { left: 46, top: 16, width: W - 62, height: H - 42 };
        var maxVal = Math.max.apply(null, values.concat([0]));
        if (maxVal <= 0) maxVal = 1;
        maxVal = maxVal * 1.12;
        var svg = svgEl('svg', { viewBox: '0 0 ' + W + ' ' + H, role: 'img' });
        drawAxes(svg, box, maxVal, labels, opts.showEvery);

        var step = box.width / Math.max(labels.length, 1);
        var bw = Math.max(3, Math.min(26, step * 0.55));
        var color = COLORS[opts.color] || COLORS.primary;
        values.forEach(function (v, i) {
            var h = Math.max(0, box.height * (v / maxVal));
            var x = box.left + step * i + (step - bw) / 2;
            var y = box.top + box.height - h;
            var rect = svgEl('rect', {
                x: x, y: y, width: bw, height: h, rx: 3, fill: color, opacity: 0.88
            });
            var tip = svgEl('title', {});
            tip.textContent = labels[i] + '：' + fmt(v) + (opts.unit ? ' ' + opts.unit : '');
            rect.appendChild(tip);
            if (h > 0.5) svg.appendChild(rect);
        });
        container.appendChild(svg);
    };

    window.renderLineChart = function (container, labels, values, opts) {
        if (!container) return;
        opts = opts || {};
        container.innerHTML = '';
        if (!labels || !labels.length) {
            container.innerHTML = '<div class="chart-empty">暂无数据</div>';
            return;
        }
        var W = 720, H = opts.height || 250;
        var box = { left: 46, top: 16, width: W - 62, height: H - 42 };
        var maxVal = Math.max.apply(null, values.concat([0]));
        if (maxVal <= 0) maxVal = 1;
        maxVal = maxVal * 1.12;
        var svg = svgEl('svg', { viewBox: '0 0 ' + W + ' ' + H, role: 'img' });
        drawAxes(svg, box, maxVal, labels, opts.showEvery);

        var color = COLORS[opts.color] || COLORS.primary;
        var pts = values.map(function (v, i) {
            var x = box.left + (values.length === 1 ? box.width / 2 : box.width * i / (values.length - 1));
            var y = box.top + box.height - box.height * (v / maxVal);
            return [x, y];
        });
        var line = pts.map(function (p) { return p[0].toFixed(1) + ',' + p[1].toFixed(1); }).join(' ');
        svg.appendChild(svgEl('polyline', {
            points: line, fill: 'none', stroke: color, 'stroke-width': 2,
            'stroke-linejoin': 'round', 'stroke-linecap': 'round'
        }));
        var area = pts.map(function (p) { return p[0].toFixed(1) + ',' + p[1].toFixed(1); }).join(' ') +
            ' ' + pts[pts.length - 1][0].toFixed(1) + ',' + (box.top + box.height) +
            ' ' + pts[0][0].toFixed(1) + ',' + (box.top + box.height);
        svg.appendChild(svgEl('polygon', {
            points: area, fill: color, opacity: 0.09
        }));
        pts.forEach(function (p, i) {
            var c = svgEl('circle', {
                cx: p[0], cy: p[1], r: 3, fill: '#fff', stroke: color, 'stroke-width': 2
            });
            var tip = svgEl('title', {});
            tip.textContent = labels[i] + '：' + fmt(values[i]) + (opts.unit ? ' ' + opts.unit : '');
            c.appendChild(tip);
            svg.appendChild(c);
        });
        container.appendChild(svg);
    };

    /* ---------- 统一数量输入规则 ---------- */
    var DISCRETE_UNITS = [
        '个', '支', '张', '包', '瓶', '盒', '袋', '罐', '卷', '块', '根', '棵',
        '条', '把', '件', '双', '片', '粒', '只', '套', '台', '本', '册', '份',
        '碗', '杯', '听', '桶', '箱', '组', '枚', '颗', '副', '对', '节', '辆'
    ];

    window.isDiscreteUnit = function (unit) {
        return DISCRETE_UNITS.indexOf(String(unit || '').trim()) !== -1;
    };

    window.quantityInputError = function (raw, unit, allowZero) {
        var text = String(raw === null || raw === undefined ? '' : raw).trim();
        if (!text || !/^[+-]?(?:\d+(?:\.\d*)?|\.\d+)$/.test(text)) return '数量格式不正确';
        var value = Number(text);
        if (!Number.isFinite(value)) return '数量格式不正确';
        if (value < 0) return '数量不能为负数';
        if (value === 0 && !allowZero) return '数量必须大于 0';
        if (window.isDiscreteUnit(unit) && !Number.isInteger(value)) {
            return '该物品单位为「' + unit + '」，请填写整数';
        }
        if (!window.isDiscreteUnit(unit)) {
            var normalized = text.replace(/^[+-]/, '');
            var parts = normalized.split('.');
            if (parts.length === 2 && parts[1].replace(/0+$/, '').length > 3) {
                return '连续单位数量最多保留 3 位小数';
            }
        }
        return '';
    };

    window.applyQuantityRules = function (input, unit, allowZero) {
        if (!input) return;
        var discrete = window.isDiscreteUnit(unit);
        input.step = discrete ? '1' : '0.001';
        input.min = discrete ? (allowZero ? '0' : '1') : (allowZero ? '0' : '0.001');
        input.inputMode = 'decimal';
        input.title = discrete ? '离散单位请填写整数' : '连续单位最多保留 3 位小数';
    };

    /* ---------- 通用：读取内嵌 JSON ---------- */
    window.readJson = function (id, fallback) {
        var el = document.getElementById(id);
        if (!el) return fallback;
        try { return JSON.parse(el.textContent); } catch (e) { return fallback; }
    };
})();
