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

function Live({ start, note }: { start: 'map' | 'steep'; note?: string }) {
  const [l, setL] = useState<Layer>('map');
  const [s, setS] = useState(start === 'steep');
  return <LayerSwitch layer={l} steep={s} satellite note={note} onLayer={setL} onSteep={setS} />;
}
export const MapLayer: Story = { args: {} as never, render: () => <Live start="map" /> };
export const SteepnessWithLegend: Story = { args: {} as never, render: () => <Live start="steep" /> };
export const SteepnessWithoutLaserData: Story = { args: {} as never, render: () => <Live start="steep" note="No steepness data here yet" /> };
