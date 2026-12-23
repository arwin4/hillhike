import type { Preview } from '@storybook/react-vite';
import '@fontsource-variable/bricolage-grotesque';
import '../src/styles/tokens.css';
import '../src/styles/base.css';
import '../src/styles/glass.css';

// Components are shown as they sit in the panel: on paper, at the panel's width or a phone's.
const preview: Preview = {
  parameters: {
    layout: 'padded',
    backgrounds: { disable: true },
    viewport: {
      options: {
        phone: { name: 'Phone (390)', styles: { width: '390px', height: '844px' } },
        desktop: { name: 'Desktop (1440)', styles: { width: '1440px', height: '900px' } },
      },
    },
    a11y: { test: 'error' },
  },
  decorators: [
    (Story, { parameters }) => (
      <div style={{ maxWidth: parameters.width ?? 420, padding: 'var(--s-6) 22px', background: 'var(--paper)', borderRadius: 20 }}>
        <Story />
      </div>
    ),
  ],
};
export default preview;
