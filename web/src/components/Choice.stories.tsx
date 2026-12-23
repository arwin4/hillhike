import { useState } from 'react';
import type { Meta, StoryObj } from '@storybook/react-vite';
import Choice from './Choice';

const meta = { title: 'Controls/Choice', component: Choice } satisfies Meta<typeof Choice>;
export default meta;
type Story = StoryObj<typeof meta>;

function Live({ disabled }: { disabled?: boolean }) {
  const [v, setV] = useState<'short' | 'mid' | 'long'>('mid');
  return <Choice name="len" legend="Length" value={v} disabled={disabled} onChange={setV}
    options={[['short', 'Short · 5–10 km'], ['mid', 'Medium · 10–20 km'], ['long', 'Long · 20–30 km']]} />;
}
export const Length: Story = { args: {} as never, render: () => <Live /> };
export const Disabled: Story = { args: {} as never, render: () => <Live disabled /> };
export const OnOff: Story = {
  args: {} as never,
  render: function Render() {
    const [v, setV] = useState(false);
    return <Choice name="exact" legend="Start" value={v} onChange={setV} options={[[false, 'Around Dorking'], [true, 'Exact spot']]} />;
  },
};
