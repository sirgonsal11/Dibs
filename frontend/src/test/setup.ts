import "@testing-library/jest-dom/vitest";

// jsdom has no object URLs, and Vitest's stand-in cannot read jsdom files.
URL.createObjectURL = () => "blob:test-preview";
URL.revokeObjectURL = () => {};
