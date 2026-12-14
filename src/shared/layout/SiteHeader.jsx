import { useEffect, useState } from "react";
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
  const { pathname, hash } = useLocation();
  const isHome = pathname === "/";
  useEffect(() => { if (!hash) window.scrollTo({ top: 0, behavior: "instant" }); }, [pathname, hash]);
  // Separate activation and release thresholds prevent a resize/scroll feedback loop.
  useEffect(() => {
    const desktop = window.matchMedia("(min-width: 1024px)");
    let frame = 0;
    const update = () => {
      frame = 0;
      const y = window.scrollY;
      setCompact(previous => desktop.matches && (previous ? y > 24 : y >= 120));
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
  return (
    <header className={`rd-header${isHome ? " rd-header-home" : ""}`} data-compact={compact ? "true" : "false"}>
      <div className="rd-panoramic-shell rd-header-inner">
        <Link to="/" className="rd-brand" onClick={() => setOpen(false)}>
          <span className="rd-logo"><img src={logo} alt="IM Estratégia e Gestão" /></span>
          <span className="rd-brand-positioning">Consultoria em transformação,<br />estratégia e governança</span>
        </Link>
        <button className="rd-menu-toggle" type="button" aria-expanded={open} aria-controls="rd-nav" onClick={() => setOpen(!open)}>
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
