import { useEffect, useRef, useState } from "react";
import { Link, useLocation } from "react-router-dom";
import logo from "../../assets/logo-im-transparent.png";

const items = [
  { label: "Soluções", href: "/#atuacao" },
  { label: "Insights", href: "/insights" },
  { label: "Observatório", href: "/observatorio/" },
  { label: "Sobre a IM", href: "/sobre-a-im" },
  { label: "Metodologia", href: "/#metodologia" }
];

export default function SiteHeader() {
  const [open, setOpen] = useState(false);
  const [compact, setCompact] = useState(false);
  const compactRef = useRef(false);
  const inlineRef = useRef(null);
  const headerRef = useRef(null);
  const toggleRef = useRef(null);
  const { pathname, hash } = useLocation();
  const isHome = pathname === "/";
  useEffect(() => { if (!hash) window.scrollTo({ top: 0, behavior: "instant" }); }, [pathname, hash]);
  // Separate activation and release thresholds prevent a resize/scroll feedback loop.
  useEffect(() => {
    const desktop = window.matchMedia("(min-width: 900px)");
    let frame = 0;
    const update = () => {
      frame = 0;
      const y = window.scrollY;
      const next = desktop.matches && (compactRef.current ? y > 24 : y >= 120);
      const inline = desktop.matches && !next;
      if (compactRef.current !== next) {
        compactRef.current = next;
        setCompact(next);
      }
      if (inlineRef.current !== inline) {
        inlineRef.current = inline;
        setOpen(false);
      }
    };
    const schedule = () => {
      if (!frame) frame = window.requestAnimationFrame(update);
    };
    window.addEventListener("scroll", schedule, { passive: true });
    desktop.addEventListener("change", schedule);
    schedule();
    return () => {
      window.removeEventListener("scroll", schedule);
      desktop.removeEventListener("change", schedule);
      if (frame) window.cancelAnimationFrame(frame);
    };
  }, [pathname]);
  // The measured closed header height is shared by all anchor targets and reading indexes.
  useEffect(() => {
    const header = headerRef.current;
    const page = header.parentElement;
    const update = () => page.style.setProperty("--rd-header-offset", header.getBoundingClientRect().height + "px");
    const observer = new ResizeObserver(update);
    observer.observe(header);
    update();
    return () => { observer.disconnect(); page.style.removeProperty("--rd-header-offset"); };
  }, [pathname]);

  // Native hash links keep their URL/history semantics. Re-align once the
  // compact transition has finished, rather than leaving an obsolete offset.
  useEffect(() => {
    let frame = 0, timer = 0;
    const cancel = () => { window.cancelAnimationFrame(frame); window.clearTimeout(timer); };
    const align = fragment => {
      let id;
      try { id = decodeURIComponent(fragment.slice(1)); } catch { return; }
      const target = document.getElementById(id);
      if (target && headerRef.current?.parentElement.contains(target)) target.scrollIntoView({ block: "start", behavior: "instant" });
    };
    const schedule = fragment => {
      cancel();
      if (!fragment || fragment === "#") return;
      frame = window.requestAnimationFrame(() => align(fragment));
      timer = window.setTimeout(() => align(fragment), 320);
    };
    const onHash = () => schedule(window.location.hash);
    const onClick = event => {
      if (event.defaultPrevented || event.button !== 0 || event.metaKey || event.ctrlKey || event.altKey || event.shiftKey) return;
      const link = event.target.closest?.("a[href]");
      if (!link || (link.target && link.target !== "_self") || link.hasAttribute("download")) return;
      const url = new URL(link.href, window.location.href);
      if (url.origin === window.location.origin && url.pathname === window.location.pathname && url.search === window.location.search && url.hash) schedule(url.hash);
    };
    window.addEventListener("hashchange", onHash);
    document.addEventListener("click", onClick);
    window.addEventListener("wheel", cancel, { passive: true });
    window.addEventListener("touchstart", cancel, { passive: true });
    onHash();
    return () => {
      cancel();
      window.removeEventListener("hashchange", onHash);
      document.removeEventListener("click", onClick);
      window.removeEventListener("wheel", cancel);
      window.removeEventListener("touchstart", cancel);
    };
  }, [pathname]);

  useEffect(() => {
    if (!open) return;
    const outside = event => { if (!headerRef.current?.contains(event.target)) setOpen(false); };
    const escape = event => { if (event.key === "Escape") { setOpen(false); toggleRef.current?.focus({ preventScroll: true }); } };
    document.addEventListener("pointerdown", outside);
    document.addEventListener("keydown", escape);
    return () => {
      document.removeEventListener("pointerdown", outside);
      document.removeEventListener("keydown", escape);
    };
  }, [open]);
  return (
    <header ref={headerRef} className={`rd-header${isHome ? " rd-header-home" : ""}`} data-compact={compact ? "true" : "false"}>
      <div className="rd-panoramic-shell rd-header-inner">
        <Link to="/" className="rd-brand" onClick={() => setOpen(false)}>
          <span className="rd-logo"><img src={logo} alt="IM Estratégia e Gestão" /></span>
          <span className="rd-brand-positioning">Consultoria em transformação,<br />estratégia e governança</span>
        </Link>
        <button ref={toggleRef} className="rd-menu-toggle" type="button" aria-expanded={open} aria-controls="rd-nav" onClick={() => setOpen(!open)}>
          {open ? "Fechar" : "Menu"}
        </button>
        <nav id="rd-nav" aria-label="Navegação principal" className={open ? "rd-nav rd-nav-open" : "rd-nav"}>
          {items.map(item => !item.href.includes("#") ? (
            <Link key={item.href} to={item.href} aria-current={pathname === item.href ? "page" : undefined} onClick={() => setOpen(false)}>{item.label}</Link>
          ) : (
            <a key={item.href} href={item.href} onClick={() => setOpen(false)}>{item.label}</a>
          ))}
          <a className="rd-button rd-header-cta" href="/#contato" onClick={() => setOpen(false)}>Fale conosco</a>
        </nav>
      </div>
    </header>
  );
}
