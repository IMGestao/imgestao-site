import { useState } from "react";
import { colors } from "./topics";

const glyphs = [
  "M3 20V13H7V20ZM10 20V9H14V20ZM17 20V4H21V20Z",
  "M12 3L20 6V12Q20 17 12 21Q4 17 4 12V6ZM8 12L11 15L16 9",
  "M4 5H9V10H4ZM15 14H20V19H15ZM9 7H17V14M6 10V17H15"
];

export default function TopicGlobe({items, selected, select, stageRef, canvasRef}) {
  const [preview, setPreview] = useState(null);
  const caption = items.includes(preview) ? preview : selected;
  return (
    <div className="globe-figure">
      <div className="globe-stage" id="topic-globe" ref={stageRef} role="group" aria-label="Esfera interativa de temas">
        <canvas ref={canvasRef} aria-hidden="true" />
        {items.map(topic => (
          <button key={topic.name} type="button" className="globe-node"
            style={{"--tone":colors[topic.axis]}} aria-label={topic.name} aria-pressed={topic === selected}
            title={topic.name} onPointerEnter={() => setPreview(topic)} onPointerLeave={() => setPreview(null)}
            onFocus={() => setPreview(topic)} onBlur={() => setPreview(null)} onClick={() => select(topic)}>
            <span className="globe-hex" aria-hidden="true">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.4"><path d={glyphs[topic.axis]} /></svg>
            </span>
          </button>
        ))}
      </div>
      <p className="globe-caption" style={{color:colors[caption.axis]}}>{caption.name}</p>
    </div>
  );
}
