import { defineConfig } from 'vitest/config';
import { resolve } from 'node:path';

export default defineConfig({
    root: import.meta.dirname,

    test: {
        projects: [
            {
                extends: './openwebui/vite.config.ts',
                root: resolve(import.meta.dirname, 'openwebui'),

                test: {
                    name: 'open-webui',

                    include: [
                        'src/**/*.{test,spec}.{js,ts}'
                    ],

                    exclude: [
                        // TODO: Restore once Svelte 5 SSR compatibility is resolved.
                        'src/lib/components/image-accessibility.test.ts'
                    ]
                }
            }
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