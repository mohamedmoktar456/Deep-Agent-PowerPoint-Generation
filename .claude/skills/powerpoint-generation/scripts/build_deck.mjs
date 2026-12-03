import fs from "node:fs/promises";
import path from "node:path";
import process from "node:process";
import pptxgen from "pptxgenjs";

const C = {
  navy: "173448",
  deep: "102635",
  ink: "1D2C35",
  muted: "5D6F78",
  teal: "33A68B",
  mint: "B9E4D7",
  gold: "E4AD53",
  paper: "F7F9F8",
  white: "FFFFFF",
  line: "D8E2E3",
  pale: "EAF2EF",
};
const FONT = "Arial";

function argsFrom(argv) {
  const values = {};
  for (let i = 2; i < argv.length; i += 1) {
    if (argv[i].startsWith("--")) values[argv[i].slice(2)] = argv[i + 1];
  }
  if (!values.spec || !values.output) {
    throw new Error("Usage: node build_deck.mjs --spec <input.json> --output <deck.pptx>");
  }
  return values;
}

function addText(slide, text, options = {}) {
  slide.addText(String(text ?? ""), {
    fontFace: FONT,
    margin: 0,
    breakLine: false,
    color: C.ink,
    ...options,
  });
}

function addShape(slide, pptx, type, options) {
  slide.addShape(type, { line: { color: C.white, transparency: 100 }, ...options });
}

function addCover(pptx, spec) {
  const slide = pptx.addSlide();
  slide.background = { color: C.deep };
  addText(slide, "FIELD NOTE  /  DECISION BRIEF", {
    x: 0.72, y: 0.68, w: 5.5, h: 0.3,
    color: C.mint, fontSize: 11, bold: true, charSpacing: 1.1,
  });
  addText(slide, spec.title, {
    x: 0.72, y: 1.55, w: 6.9, h: 1.72,
    color: C.white, fontSize: 35, bold: true, breakLine: false,
    valign: "mid", fit: "shrink",
  });
  addText(slide, spec.subtitle, {
    x: 0.76, y: 3.48, w: 6.25, h: 0.8,
    color: "DCE7E6", fontSize: 17, valign: "top", fit: "shrink",
  });
  addShape(slide, pptx, pptx.ShapeType.line, {
    x: 0.76, y: 4.7, w: 1.0, h: 0,
    line: { color: C.gold, width: 2.3 },
  });
  addText(slide, `${spec.audience ?? "Prepared for decision makers"}  /  ${spec.date ?? ""}`, {
    x: 0.76, y: 4.92, w: 6.2, h: 0.3,
    color: "DCE7E6", fontSize: 11,
  });

  // Editable concept illustration: sun, solar array, and storage block.
  addShape(slide, pptx, pptx.ShapeType.ellipse, {
    x: 10.2, y: 0.88, w: 1.05, h: 1.05,
    fill: { color: C.gold },
  });
  addShape(slide, pptx, pptx.ShapeType.line, {
    x: 8.5, y: 2.35, w: 3.5, h: 0,
    line: { color: "63808A", width: 1.1, transparency: 20 },
  });
  addShape(slide, pptx, pptx.ShapeType.rect, {
    x: 8.2, y: 2.85, w: 3.55, h: 2.12,
    rectRadius: 0.06,
    fill: { color: "234B5A" },
    line: { color: "77BDA9", width: 1.1 },
  });
  for (let i = 1; i < 4; i += 1) {
    addShape(slide, pptx, pptx.ShapeType.line, {
      x: 8.2 + i * 0.71, y: 2.86, w: 0, h: 2.1,
      line: { color: "6A9F97", width: 0.75, transparency: 15 },
    });
  }
  for (let i = 1; i < 3; i += 1) {
    addShape(slide, pptx, pptx.ShapeType.line, {
      x: 8.21, y: 2.85 + i * 0.7, w: 3.53, h: 0,
      line: { color: "6A9F97", width: 0.75, transparency: 15 },
    });
  }
  addShape(slide, pptx, pptx.ShapeType.rect, {
    x: 11.65, y: 4.12, w: 0.92, h: 1.65,
    fill: { color: "DCEAE5" },
    line: { color: C.mint, width: 1.1 },
  });
  addShape(slide, pptx, pptx.ShapeType.rect, {
    x: 11.96, y: 3.94, w: 0.3, h: 0.18,
    fill: { color: "DCEAE5" },
  });
  addShape(slide, pptx, pptx.ShapeType.rect, {
    x: 11.88, y: 4.58, w: 0.46, h: 0.78,
    fill: { color: C.teal },
  });
  addText(slide, spec.source_note || "Source: User-provided brief; no external data.", {
    x: 0.76, y: 6.95, w: 8.8, h: 0.24,
    color: "B9C9CA", fontSize: 9,
  });
  slide.addNotes(spec.speaker_notes ?? "Cover. See the project brief and source note for context.");
  return slide;
}

function addHeader(slide, pptx, spec, item, index) {
  slide.background = { color: C.paper };
  addText(slide, item.title, {
    x: 0.68, y: 0.76, w: 12.0, h: 0.58,
    color: C.navy, fontSize: 27, bold: true, fit: "shrink", valign: "mid",
  });
  if (item.takeaway) {
    addText(slide, item.takeaway, {
      x: 0.7, y: 1.48, w: 11.85, h: 0.45,
      color: C.muted, fontSize: 14.5, fit: "shrink", valign: "top",
    });
  }
  addShape(slide, pptx, pptx.ShapeType.line, {
    x: 0.7, y: 2.08, w: 11.92, h: 0,
    line: { color: C.line, width: 0.8 },
  });
}

function addChrome(slide, spec, item, index) {
  addText(slide, item.kicker || spec.section_label || "INVESTMENT CASE", {
    x: 0.68, y: 0.31, w: 5.0, h: 0.34,
    color: C.teal, fontSize: 9.5, bold: true, charSpacing: 1.0,
  });
  const source = item.source_note || spec.source_note || "Source: User-provided brief; no external data.";
  addText(slide, source, {
    x: 0.7, y: 6.95, w: 11.5, h: 0.3,
    color: C.muted, fontSize: 9.5, fit: "shrink",
  });
  addText(slide, String(index + 1).padStart(2, "0"), {
    x: 12.15, y: 6.95, w: 0.48, h: 0.28,
    color: C.muted, fontSize: 9, align: "right",
  });
  if (item.speaker_notes) slide.addNotes(`Source: ${source}\n\n${item.speaker_notes}`);
  else slide.addNotes(`Source: ${source}`);
}

function addMetrics(slide, pptx, item) {
  const metrics = item.metrics ?? [];
  const gap = 0.28;
  const left = 0.82;
  const width = (11.72 - gap * (metrics.length - 1)) / metrics.length;
  const top = 2.65;
  metrics.forEach((metric, i) => {
    const x = left + i * (width + gap);
    if (i > 0) {
      addShape(slide, pptx, pptx.ShapeType.line, {
        x: x - gap / 2, y: top - 0.13, w: 0, h: 2.7,
        line: { color: C.line, width: 1 },
      });
    }
    addText(slide, metric.value, {
      x, y: top, w: width - 0.1, h: 0.88,
      color: C.teal, fontSize: 34, bold: true, fit: "shrink",
    });
    addText(slide, metric.label, {
      x, y: top + 1.07, w: width - 0.1, h: 0.48,
      color: C.navy, fontSize: 16, bold: true, fit: "shrink",
    });
    addText(slide, metric.context ?? "", {
      x, y: top + 1.68, w: width - 0.1, h: 0.68,
      color: C.muted, fontSize: 11.5, fit: "shrink", valign: "top",
    });
  });
}

function addChart(slide, pptx, item) {
  const chart = item.chart;
  const series = chart.series.map((s) => ({
    name: s.name,
    labels: chart.categories,
    values: s.values,
  }));
  slide.addChart(pptx.ChartType.bar, series, {
    x: 0.82, y: 2.52, w: 7.35, h: 3.85,
    catAxisLabelFontFace: FONT,
    catAxisLabelFontSize: 12,
    catAxisLabelColor: C.ink,
    valAxisLabelFontFace: FONT,
    valAxisLabelFontSize: 10,
    valAxisLabelColor: C.muted,
    valAxisMinVal: 0,
    valAxisMaxVal: chart.max_value,
    valAxisHidden: true,
    valGridLine: { color: C.line, size: 1, style: "solid" },
    valAxisLabelFormatCode: "0.00",
    showLegend: series.length > 1,
    showTitle: false,
    showValue: true,
    showCatName: false,
    showSerName: false,
    dataLabelPosition: "outEnd",
    dataLabelColor: C.navy,
    dataLabelFormatCode: `${chart.value_prefix ?? ""}0.00`,
    chartColors: [C.teal, C.gold, C.navy, "86BDB0"],
    showCatName: false,
    showValAxisTitle: false,
    showCatAxisTitle: false,
    catAxisLineColor: C.line,
    valAxisLineColor: C.line,
    chartArea: { fill: { color: C.paper, transparency: 100 } },
    plotArea: { fill: { color: C.paper, transparency: 100 } },
    layout: { x: 0.03, y: 0.05, w: 0.93, h: 0.84 },
  });
  addText(slide, chart.title, {
    x: 0.88, y: 2.24, w: 7.1, h: 0.32,
    color: C.muted, fontSize: 11, bold: true,
  });
  if (item.chart_callout_value || item.chart_callout_label || item.chart_callout) {
    addText(slide, item.chart_callout_value, {
      x: 9.0, y: 2.88, w: 2.75, h: 0.86,
      color: C.teal, fontSize: 36, bold: true, align: "center", fit: "shrink",
    });
    addText(slide, item.chart_callout_label, {
      x: 8.82, y: 3.82, w: 3.15, h: 0.52,
      color: C.navy, fontSize: 15, bold: true, align: "center", fit: "shrink",
    });
    addText(slide, item.chart_callout ?? "", {
      x: 8.87, y: 4.5, w: 3.05, h: 1.1,
      color: C.muted, fontSize: 12, align: "center", valign: "top", fit: "shrink",
    });
  }
}

function addTable(slide, pptx, item) {
  const table = item.table;
  const rows = [
    table.columns.map((value) => ({
      text: String(value),
      options: { bold: true, color: C.white, fill: C.navy, fontFace: FONT, fontSize: 12 },
    })),
    ...table.rows.map((row, r) => row.map((value, c) => ({
      text: String(value),
      options: {
        color: C.ink,
        fill: r % 2 === 0 ? C.white : "F0F4F2",
        fontFace: FONT,
        fontSize: 12,
        bold: c === 0 || r === table.rows.length - 1,
        align: c > 0 ? "right" : "left",
      },
    }))),
  ];
  slide.addTable(rows, {
    x: 0.82, y: 2.25, w: 11.72, h: 3.75,
    colW: Array(table.columns.length).fill(11.72 / table.columns.length),
    rowH: 0.64,
    margin: [0.08, 0.16, 0.08, 0.16],
    border: { type: "solid", color: C.line, pt: 0.7 },
    color: C.ink,
    fontFace: FONT,
    fontSize: 12,
    autoFit: false,
    valign: "mid",
  });
  if (item.table_note) {
    addText(slide, item.table_note, {
      x: 0.84, y: 6.28, w: 11.6, h: 0.42,
      color: C.muted, fontSize: 11, fit: "shrink",
    });
  }
}

function addColumns(slide, pptx, item) {
  const items = item.items ?? [];
  const gap = 0.34;
  const left = 0.82;
  const width = (11.72 - gap * (items.length - 1)) / items.length;
  items.forEach((entry, i) => {
    const x = left + i * (width + gap);
    addShape(slide, pptx, pptx.ShapeType.line, {
      x, y: 2.55, w: 0.56, h: 0,
      line: { color: i === 1 ? C.gold : C.teal, width: 2.8 },
    });
    if (entry.tag) {
      addText(slide, entry.tag, {
        x, y: 2.76, w: width - 0.08, h: 0.24,
        color: C.teal, fontSize: 9, bold: true, charSpacing: 0.7,
      });
    }
    addText(slide, entry.title, {
      x, y: 3.05, w: width - 0.12, h: 0.7,
      color: C.navy, fontSize: 18, bold: true, fit: "shrink",
    });
    addText(slide, entry.body, {
      x, y: 3.92, w: width - 0.15, h: 1.55,
      color: C.muted, fontSize: 13, fit: "shrink", valign: "top",
    });
  });
}

function addTimeline(slide, pptx, item) {
  const items = item.items ?? [];
  const gap = 0.34;
  const left = 0.82;
  const width = (11.72 - gap * (items.length - 1)) / items.length;
  const centerY = 3.1;
  addShape(slide, pptx, pptx.ShapeType.line, {
    x: left + 0.1, y: centerY, w: 11.2, h: 0,
    line: { color: C.line, width: 2 },
  });
  items.forEach((entry, i) => {
    const x = left + i * (width + gap);
    const dotX = x + 0.12;
    addShape(slide, pptx, pptx.ShapeType.ellipse, {
      x: dotX, y: centerY - 0.13, w: 0.26, h: 0.26,
      fill: { color: i === items.length - 1 ? C.gold : C.teal },
    });
    addText(slide, entry.period, {
      x, y: 2.38, w: width - 0.08, h: 0.32,
      color: C.teal, fontSize: 10, bold: true, charSpacing: 0.3,
    });
    addText(slide, entry.title, {
      x, y: 3.62, w: width - 0.12, h: 0.62,
      color: C.navy, fontSize: 17, bold: true, fit: "shrink",
    });
    addText(slide, entry.body, {
      x, y: 4.38, w: width - 0.16, h: 1.05,
      color: C.muted, fontSize: 12.5, fit: "shrink", valign: "top",
    });
  });
}

function addInsight(slide, pptx, item) {
  const bullets = item.bullets ?? [];
  bullets.forEach((bullet, i) => {
    const y = 2.35 + i * 0.82;
    addShape(slide, pptx, pptx.ShapeType.ellipse, {
      x: 1.0, y: y + 0.09, w: 0.2, h: 0.2,
      fill: { color: i === 0 ? C.gold : C.teal },
    });
    addText(slide, bullet, {
      x: 1.38, y, w: 10.8, h: 0.52,
      color: C.ink, fontSize: 18, fit: "shrink", valign: "mid",
    });
  });
}

function addBodySlide(pptx, spec, item, index) {
  const slide = pptx.addSlide();
  addHeader(slide, pptx, spec, item, index);
  switch (item.layout) {
    case "metrics": addMetrics(slide, pptx, item); break;
    case "chart": addChart(slide, pptx, item); break;
    case "table": addTable(slide, pptx, item); break;
    case "columns": addColumns(slide, pptx, item); break;
    case "timeline": addTimeline(slide, pptx, item); break;
    case "insight": addInsight(slide, pptx, item); break;
    default: throw new Error(`Unsupported slide layout: ${item.layout}`);
  }
  addChrome(slide, spec, item, index);
  return slide;
}

function assertSpec(spec) {
  if (!spec || typeof spec.title !== "string" || !spec.title.trim()) throw new Error("Deck title is required.");
  if (!Array.isArray(spec.slides) || spec.slides.length < 1 || spec.slides.length > 12) {
    throw new Error("Provide between 1 and 12 content slides.");
  }
  for (const [i, slide] of spec.slides.entries()) {
    if (!slide.title || !slide.layout) throw new Error(`Slide ${i + 1} needs a title and layout.`);
    if (slide.layout === "chart" && !slide.chart) throw new Error(`Slide ${i + 1} needs chart data.`);
    if (slide.layout === "table" && !slide.table) throw new Error(`Slide ${i + 1} needs table data.`);
  }
}

async function main() {
  const args = argsFrom(process.argv);
  const specPath = path.resolve(args.spec);
  const outputPath = path.resolve(args.output);
  const spec = JSON.parse(await fs.readFile(specPath, "utf8"));
  assertSpec(spec);
  await fs.mkdir(path.dirname(outputPath), { recursive: true });

  const pptx = new pptxgen();
  pptx.layout = "LAYOUT_WIDE";
  pptx.author = "Deep Agent PowerPoint Studio";
  pptx.subject = "Benchmark presentation generated from a shared skill and renderer";
  pptx.title = spec.title;
  pptx.company = "Project benchmark";
  pptx.lang = "en-US";
  pptx.theme = {
    headFontFace: FONT,
    bodyFontFace: FONT,
    lang: "en-US",
  };

  addCover(pptx, spec);
  spec.slides.forEach((item, index) => addBodySlide(pptx, spec, item, index));
  await pptx.writeFile({ fileName: outputPath });
  const stat = await fs.stat(outputPath);
  process.stdout.write(JSON.stringify({ output: outputPath, slides: spec.slides.length + 1, bytes: stat.size }) + "\n");
}

main().catch((error) => {
  process.stderr.write(`${error.stack ?? error.message}\n`);
  process.exitCode = 1;
});
