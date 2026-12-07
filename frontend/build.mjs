
import { build } from "esbuild";

import { fileURLToPath } from "node:url";

import path from "node:path";


const currentDirectory = path.dirname(
    fileURLToPath(import.meta.url)
);


try {

    await build({

        entryPoints: [
            path.join(
                currentDirectory,
                "dashboard-charts.jsx"
            )
        ],

        outfile: path.join(
            currentDirectory,
            "../app/static/dashboard-charts.bundle.js"
        ),

        bundle: true,

        minify: true,

        platform: "browser",

        format: "iife",

        target: ["es2020"],

        jsx: "automatic",

        define: {
            "process.env.NODE_ENV": '"production"'
        },

        legalComments: "eof",

        logLevel: "info"
    });

    console.log(
        "BillFlow Recharts build completed successfully."
    );

} catch (error) {

    console.error(
        "Frontend build failed:",
        error
    );

    process.exit(1);
}
