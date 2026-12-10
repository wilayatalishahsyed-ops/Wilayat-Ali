const fs = require("node:fs");
const path = require("node:path");

const outputDirectory = path.join(__dirname, "dist");
fs.rmSync(outputDirectory, { recursive: true, force: true });
fs.mkdirSync(outputDirectory, { recursive: true });

for (const filename of ["index.html", "styles.css", "app.js"]) {
  fs.copyFileSync(path.join(__dirname, filename), path.join(outputDirectory, filename));
}
fs.cpSync(path.join(__dirname, "assets"), path.join(outputDirectory, "assets"), { recursive: true });

const apiBaseUrl = process.env.PORTFOLIO_API_BASE_URL || "";
fs.writeFileSync(
  path.join(outputDirectory, "api-config.js"),
  `window.PORTFOLIO_API_BASE_URL = ${JSON.stringify(apiBaseUrl)};\n`,
);
