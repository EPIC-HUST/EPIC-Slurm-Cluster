(() => {
  const key = 'epic-docs-theme';
  let dark = false;
  try {
    dark = localStorage.getItem(key) === 'dark';
  } catch {
    // Storage may be disabled. The toggle still works for this page.
  }
  if (dark) jtd.setTheme('dark');

  jtd.onReady(() => {
    const button = document.getElementById('epic-theme');
    if (!button) return;

    function label() {
      button.setAttribute('aria-pressed', String(dark));
      button.title = dark ? '切换到浅色模式' : '切换到深色模式';
    }
    label();
    button.hidden = false;
    button.addEventListener('click', () => {
      dark = !dark;
      const theme = dark ? 'dark' : 'default';
      jtd.setTheme(theme);
      label();
      try {
        localStorage.setItem(key, theme);
      } catch {
        // Keep the current selection in memory.
      }
    });
  });
})();

// JTD builds the Lunr index on DOMContentLoaded. Its default trimmer
// strips Chinese characters from both ends of each indexed term.
((lunr) => {
  if (typeof lunr?.trimmer !== 'function' ||
      typeof lunr.Token?.prototype?.update !== 'function' ||
      typeof lunr.Pipeline?.registerFunction !== 'function') return;

  const trim = token => token.update(text =>
    text.replace(/^[^\w\u3400-\u9fff]+|[^\w\u3400-\u9fff]+$/g, '')
  );
  lunr.Pipeline.registerFunction(trim, 'epic-trimmer');
  lunr.trimmer = trim;
})(window.lunr);
