import { colors } from "./topics";

function surface(size) {
  const cells = [];
  const mid = (size - 1) / 2;
  for (let z = mid; z >= -mid; z--) {
    for (let y = -mid; y <= mid; y++) {
      for (let x = -mid; x <= mid; x++) {
        const faces = [];
        if (z === mid) faces.push("front");
        if (x === mid) faces.push("right");
        if (y === -mid) faces.push("top");
        if (z === -mid) faces.push("back");
        if (x === -mid) faces.push("left");
        if (y === mid) faces.push("bottom");
        if (faces.length) cells.push({ x, y, z, faces });
      }
    }
  }
  return cells;
}

export default function TopicCube({ items, selected, select, stageRef, cubeRef }) {
  const size = items.length > 8 ? 3 : 2;
  const cells = surface(size);
  return (
    <div className="topic-stage" id="topic-cube" ref={stageRef} role="group" aria-label="Cubo de temas">
      <div className="topic-cube" ref={cubeRef} style={{ "--size": size }}>
        {cells.map(({ x, y, z, faces }, index) => {
          // Distribute the interactive pieces over the entire outer shell.
          const rank = Math.floor(index * items.length / cells.length);
          const topic = index === Math.ceil(rank * cells.length / items.length) ? items[rank] : null;
          const Piece = topic ? "button" : "div";
          return (
            <Piece key={index} className="topic-piece"
              style={{ "--x": x, "--y": y, "--z": z, "--tone": topic ? colors[topic.axis] : "#58718a" }}
              data-face={faces[0]} aria-hidden={topic ? undefined : true}
              {...(topic && { type: "button", "aria-label": topic.name, "aria-pressed": selected === topic, onClick: () => select(topic) })}>
              {faces.map(face => <span aria-hidden="true" key={face} className={`piece-face face-${face}`}>{topic?.name}</span>)}
            </Piece>
          );
        })}
      </div>
    </div>
  );
}
