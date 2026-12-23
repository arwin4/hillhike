import { useState } from 'react';
import type { Meta, StoryObj } from '@storybook/react-vite';
import LayerSwitch from './LayerSwitch';
import type { Layer } from './MapView';

const meta = {
  title: 'Map/LayerSwitch', component: LayerSwitch,
  decorators: [Story => <div style={{ position: 'relative', height: 260, background: 'var(--moss)' }}><Story /></div>],
} satisfies Meta<typeof LayerSwitch>;
export default meta;
type Story = StoryObj<typeof meta>;

function Live({ start }: { start: Layer }) {
  const [l, setL] = useState<Layer>(start);
  return <LayerSwitch layer={l} satellite onChange={setL} />;
}
export const MapLayer: Story = { args: {} as never, render: () => <Live start="map" /> };
export const SteepnessWithLegend: Story = { args: {} as never, render: () => <Live start="steep" /> };
