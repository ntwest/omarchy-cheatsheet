const correctness = {
  "no-constant-binary-expression": "error",
  "no-dupe-keys": "error",
  "no-undef": "error",
  "no-unreachable": "error",
};

export default [
  { ignores: ["**/.*", "lib/TabMemory.js"] }, // TabMemory uses Qt's .pragma syntax.
  {
    files: ["lib/*.js"],
    languageOptions: {
      sourceType: "script",
      globals: { module: "readonly" },
    },
    rules: correctness,
  },
  {
    files: ["tests/**/*.cjs"],
    languageOptions: {
      globals: {
        __dirname: "readonly",
        clearTimeout: "readonly",
        console: "readonly",
        process: "readonly",
        setTimeout: "readonly",
      },
    },
    rules: correctness,
  },
];
