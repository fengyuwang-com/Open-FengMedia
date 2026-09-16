// FengMedia 侧栏导航：高亮当前页 + AI 工作台折叠组（FengInvest 同款下拉逻辑）
(function () {
  var path = location.pathname;
  document.querySelectorAll('.fm-nav a').forEach(function (a) {
    var p = a.getAttribute('data-p');
    if (p === '/' ? path === '/' : path.indexOf(p) === 0) a.classList.add('active');
  });

  // 折叠分组：点标题开合；当前页所在组自动展开（须在 active 高亮之后跑）
  document.querySelectorAll('[data-fold-toggle]').forEach(function (tg) {
    var grp = tg.parentElement.nextElementSibling;
    if (!grp) return;
    // 内嵌浏览器会把一次物理点击派发成多个 click（实测录到 3 个），
    // 开关逻辑被连点等于没点，这里 500ms 内的重复点击一律忽略
    var lastAt = 0;
    tg.addEventListener('click', function () {
      var now = Date.now();
      if (now - lastAt < 500) return;
      lastAt = now;
      var open = grp.hidden;
      grp.hidden = !open;
      tg.classList.toggle('expanded', open);
    });
    if (grp.querySelector('a.active')) { grp.hidden = false; tg.classList.add('expanded'); }
  });

  var sb = document.getElementById('fmSidebar'),
      scrim = document.getElementById('fmScrim');
  var toggle = document.getElementById('fmSbToggle');
  if (toggle) toggle.addEventListener('click', function () {
    sb.classList.toggle('open'); scrim.classList.toggle('show');
  });
  if (scrim) scrim.addEventListener('click', function () {
    sb.classList.remove('open'); scrim.classList.remove('show');
  });
})();
