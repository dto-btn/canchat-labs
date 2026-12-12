import { defineConfig } from 'vitest/config';

export default defineConfig({
    root: import.meta.dirname,

    test: {
        projects: [
            './openwebui/vite.config.ts',
            './openwebui-tests/frontend/vitest.config.ts'
        ],

        coverage: {
            enabled: true,
            provider: 'v8',

            include: [
                'openwebui/src/**/*.{js,ts,svelte}'
            ],

            exclude: [
                '**/*.test.*',
                '**/*.spec.*',
                '**/*.d.ts'
            ],

            reportsDirectory: './coverage',

            reporter: [
                'text',
                'json',
                'json-summary',
                'html'
            ],

            reportOnFailure: true
        }
    }
});