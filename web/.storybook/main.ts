import type { StorybookConfig } from '@storybook/react-vite';

// Storybook for the app's components (dev only: never part of the site build). The project's
// vite.config.ts is picked up, so the build-time defines (__MAPBOX_TOKEN__ ...) exist here too.
const config: StorybookConfig = {
  framework: '@storybook/react-vite',
  stories: ['../src/**/*.stories.tsx'],
  addons: ['@storybook/addon-a11y'],
  // a few relief images for the loop cards, so stories don't need a site build
  staticDirs: ['./static'],
  core: { disableTelemetry: true },
};
export default config;
