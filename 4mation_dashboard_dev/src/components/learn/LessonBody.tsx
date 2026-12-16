import { Fragment, type ReactNode } from "react";
import { gameWords } from "../../lib/winLine";

/**
 * Rendu du corps d'une leçon.
 *
 * Les leçons écrites à la main sont de simples paragraphes ; celles que produit
 * `script/solver/build_lessons.py` contiennent des tableaux, des listes et des blocs
 * `code` (lignes de coups, diagrammes ASCII). Sans ce rendu, tout apparaîtrait en un
 * seul paragraphe et les chiffres seraient illisibles.
 */
export default function LessonBody({ body }: { body: string }) {
  return <div className="mt-3 space-y-3.5 text-[17px] leading-relaxed text-tx2">{renderBlocks(body)}</div>;
}

function renderBlocks(body: string): ReactNode[] {
  const lines = body.split("\n");
  const blocks: ReactNode[] = [];
  let index = 0;

  while (index < lines.length) {
    const line = lines[index];

    if (line.trim() === "") {
      index += 1;
      continue;
    }

    if (line.startsWith("```")) {
      const code: string[] = [];
      index += 1;
      while (index < lines.length && !lines[index].startsWith("```")) {
        code.push(lines[index]);
        index += 1;
      }
      index += 1;
      blocks.push(
        <pre
          key={`code-${index}`}
          className="overflow-x-auto rounded-lg border border-line bg-tray p-3.5 font-mono text-[13px] leading-snug text-tx2"
        >
          {gameWords(code.join("\n"))}
        </pre>
      );
      continue;
    }

    if (line.startsWith("|")) {
      const rows: string[][] = [];
      while (index < lines.length && lines[index].startsWith("|")) {
        const cells = lines[index]
          .split("|")
          .slice(1, -1)
          .map((cell) => cell.trim());
        if (!cells.every((cell) => /^-+:?$/.test(cell) || cell === "---")) {
          rows.push(cells);
        }
        index += 1;
      }
      const [header, ...rest] = rows;
      blocks.push(
        <div key={`table-${index}`} className="overflow-x-auto">
          <table className="w-full border-collapse text-[15px]">
            <thead>
              <tr>
                {header?.map((cell, cellIndex) => (
                  <th
                    key={cellIndex}
                    className="border-b border-line2 px-2 py-2 text-left text-[13px] font-medium uppercase tracking-[1px] text-mut"
                  >
                    {inline(cell)}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {rest.map((row, rowIndex) => (
                <tr key={rowIndex}>
                  {row.map((cell, cellIndex) => (
                    <td
                      key={cellIndex}
                      className={`border-b border-line px-2 py-2 ${
                        cellIndex === 0 ? "text-tx2" : "text-right font-mono text-[14px] text-tx2"
                      }`}
                    >
                      {inline(cell)}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      );
      continue;
    }

    if (line.startsWith("- ")) {
      const items: string[] = [];
      while (index < lines.length && lines[index].startsWith("- ")) {
        items.push(lines[index].slice(2));
        index += 1;
      }
      blocks.push(
        <ul key={`list-${index}`} className="list-disc space-y-1 pl-5">
          {items.map((item, itemIndex) => (
            <li key={itemIndex}>{inline(item)}</li>
          ))}
        </ul>
      );
      continue;
    }

    const paragraph: string[] = [];
    while (
      index < lines.length &&
      lines[index].trim() !== "" &&
      !lines[index].startsWith("```") &&
      !lines[index].startsWith("|") &&
      !lines[index].startsWith("- ")
    ) {
      paragraph.push(lines[index]);
      index += 1;
    }
    blocks.push(
      <p key={`p-${index}`}>{inline(paragraph.join(" "))}</p>
    );
  }

  return blocks;
}

/** Gras `**x**`, italique `*x*`, code `` `x` `` — sans dépendance externe. */
function inline(text: string): ReactNode[] {
  const pattern = /(\*\*[^*]+\*\*|\*[^*]+\*|`[^`]+`)/g;
  const parts = text.split(pattern).filter((part) => part !== "");
  return parts.map((part, index) => {
    if (part.startsWith("**") && part.endsWith("**")) {
      return (
        <strong key={index} className="font-semibold text-tx">
          {gameWords(part.slice(2, -2))}
        </strong>
      );
    }
    if (part.startsWith("`") && part.endsWith("`")) {
      return (
        <code key={index} className="rounded bg-panel px-1.5 py-0.5 font-mono text-[0.85em]">
          {part.slice(1, -1)}
        </code>
      );
    }
    if (part.startsWith("*") && part.endsWith("*") && part.length > 2) {
      return (
        <em key={index} className="text-tx">
          {part.slice(1, -1)}
        </em>
      );
    }
    return <Fragment key={index}>{gameWords(part)}</Fragment>;
  });
}
