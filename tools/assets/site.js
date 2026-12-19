/* Radiant City Church — the only script the site needs.
   Replaces jQuery, Elementor, Elementor Pro, The Plus Addons, Modern Events
   Calendar and the Astra theme scripts. No dependencies. */
(function () {
  'use strict';
  var $$ = function (sel, root) { return Array.prototype.slice.call((root || document).querySelectorAll(sel)); };

  /* Entrance animations (fadeInUp, fadeInLeft, ...) when an element scrolls into view */
  var animated = $$('[data-anim]');
  function reveal(el) {
    var run = function () {
      el.classList.remove('elementor-invisible');
      el.classList.add('animated', el.getAttribute('data-anim'));
    };
    var delay = parseInt(el.getAttribute('data-anim-delay') || '0', 10);
    delay ? setTimeout(run, delay) : run();
  }
  if ('IntersectionObserver' in window && !matchMedia('(prefers-reduced-motion: reduce)').matches) {
    var io = new IntersectionObserver(function (entries) {
      entries.forEach(function (e) { if (e.isIntersecting) { io.unobserve(e.target); reveal(e.target); } });
    }, { rootMargin: '0px 0px -10% 0px' });
    animated.forEach(function (el) { io.observe(el); });
  } else {
    animated.forEach(function (el) { el.classList.remove('elementor-invisible'); });
  }

  /* Background slideshow with a slow zoom ("Ken Burns") */
  $$('[data-slideshow]').forEach(function (el) {
    var urls = JSON.parse(el.getAttribute('data-slideshow'));
    var box = document.createElement('div');
    box.className = 'rc-slideshow';
    urls.forEach(function (u, i) {
      var s = document.createElement('div');
      s.className = 'rc-slide' + (i === 0 ? ' is-active' : '');
      if (i === 0) s.style.backgroundImage = 'url("' + u + '")';
      else s.setAttribute('data-src', u);
      box.appendChild(s);
    });
    el.insertBefore(box, el.firstChild);
    var slides = box.children, cur = 0;
    if (slides.length < 2) return;
    setInterval(function () {
      var next = (cur + 1) % slides.length, n = slides[next];
      if (n.hasAttribute('data-src')) { n.style.backgroundImage = 'url("' + n.getAttribute('data-src') + '")'; n.removeAttribute('data-src'); }
      slides[cur].classList.remove('is-active');
      n.classList.add('is-active');
      cur = next;
    }, 5000);
  });

  /* Main menu: burger toggle and sub-menus on touch / mobile */
  $$('.elementor-menu-toggle').forEach(function (btn) {
    btn.addEventListener('click', function () {
      var open = btn.classList.toggle('elementor-active');
      btn.setAttribute('aria-expanded', open ? 'true' : 'false');
      // the drop-down spans the full screen width
      var menu = btn.parentNode.querySelector('nav.elementor-nav-menu--dropdown');
      if (open && menu) {
        menu.style.width = document.documentElement.clientWidth + 'px';
        menu.style.top = btn.offsetHeight + 'px';
        menu.style.left = '0px';
        menu.style.left = -menu.getBoundingClientRect().left + 'px';
      }
    });
  });
  $$('.elementor-nav-menu--dropdown .menu-item-has-children > a').forEach(function (a) {
    a.addEventListener('click', function (e) {
      var li = a.parentNode;
      if (!li.classList.contains('rc-open')) { e.preventDefault(); li.classList.add('rc-open'); }
    });
  });

  /* Accordions */
  $$('.plus-accordion-header').forEach(function (h) {
    var toggle = function () {
      var c = document.getElementById(h.getAttribute('aria-controls'));
      var open = !h.classList.contains('active');
      h.classList.toggle('active', open);
      h.setAttribute('aria-expanded', open ? 'true' : 'false');
      if (c) { c.classList.toggle('active', open); c.style.display = open ? 'block' : 'none'; }
    };
    h.addEventListener('click', toggle);
    h.addEventListener('keydown', function (e) { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); toggle(); } });
  });

  /* Tabs */
  $$('[data-rc-tabs]').forEach(function (wrap) {
    var heads = $$('.plus-tab-header', wrap), panes = $$('.plus-tab-content', wrap);
    heads.forEach(function (h) {
      h.addEventListener('click', function () {
        var tab = h.getAttribute('data-tab');
        heads.forEach(function (x) { x.classList.toggle('active', x === h); });
        panes.forEach(function (p) { p.classList.toggle('active', p.getAttribute('data-tab') === tab); });
      });
    });
  });

  /* Dismissible notice bar */
  $$('.elementor-alert-dismiss').forEach(function (b) {
    b.addEventListener('click', function () {
      var bar = b.closest('[data-sticky]') || b.closest('.elementor-alert');
      if (bar) bar.style.display = 'none';
    });
  });

  /* YouTube: show the thumbnail, load the player only when clicked */
  function bindVideos(root) {
    $$('.rc-yt', root).forEach(function (b) {
      b.addEventListener('click', function () {
        var f = document.createElement('iframe');
        f.src = 'https://www.youtube-nocookie.com/embed/' + b.getAttribute('data-yt') + '?autoplay=1&rel=0';
        f.title = b.getAttribute('aria-label') || 'YouTube video';
        f.allow = 'accelerometer; autoplay; encrypted-media; gyroscope; picture-in-picture';
        f.allowFullscreen = true;
        f.className = 'elementor-video';
        b.replaceWith(f);
      });
    });
  }
  bindVideos(document);

  /* Pop-up windows (sermon series). Closing one stops any video playing in it. */
  $$('a[data-popup]').forEach(function (a) {
    a.addEventListener('click', function (e) {
      var d = document.getElementById('popup-' + a.getAttribute('data-popup'));
      if (!d || !d.showModal) return;
      e.preventDefault();
      if (!d.rcHtml) d.rcHtml = d.innerHTML;
      d.showModal();
      document.documentElement.classList.add('rc-noscroll');
    });
  });
  $$('dialog.rc-popup').forEach(function (d) {
    d.addEventListener('click', function (e) {
      if (e.target === d || e.target.closest('.rc-popup-close')) d.close();
    });
    d.addEventListener('close', function () {
      document.documentElement.classList.remove('rc-noscroll');
      if (d.rcHtml && d.querySelector('iframe')) { d.innerHTML = d.rcHtml; bindVideos(d); }
    });
  });

  /* Image carousels: arrows scroll one photo, and it advances on its own every 5 seconds */
  $$('[data-rc-carousel]').forEach(function (car) {
    var row = car.querySelector('.swiper-wrapper');
    if (!row) return;
    var step = function (dir) {
      var slide = row.querySelector('.swiper-slide');
      var w = slide ? slide.getBoundingClientRect().width + 20 : row.clientWidth;
      var atEnd = row.scrollLeft + row.clientWidth >= row.scrollWidth - 5;
      if (dir > 0 && atEnd) row.scrollTo({ left: 0 });
      else row.scrollBy({ left: dir * w });
    };
    var prev = car.querySelector('.elementor-swiper-button-prev'), next = car.querySelector('.elementor-swiper-button-next');
    if (prev) prev.addEventListener('click', function () { step(-1); });
    if (next) next.addEventListener('click', function () { step(1); });
    setInterval(function () { if (!car.matches(':hover')) step(1); }, 5000);
  });

  /* Badges that rotate as the page scrolls */
  var spinners = $$('[data-rotate]');
  if (spinners.length && !matchMedia('(prefers-reduced-motion: reduce)').matches) {
    var ticking = false;
    var spin = function () {
      spinners.forEach(function (el) {
        el.style.transform = 'rotate(' + (window.scrollY * 0.1 * parseFloat(el.getAttribute('data-rotate'))) + 'deg)';
      });
      ticking = false;
    };
    window.addEventListener('scroll', function () { if (!ticking) { ticking = true; requestAnimationFrame(spin); } }, { passive: true });
  }
})();
