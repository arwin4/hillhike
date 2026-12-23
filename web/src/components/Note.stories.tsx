import type { Meta, StoryObj } from '@storybook/react-vite';
import { Hint, Warning } from './Note';

// Hint is quiet text for what to do or what is happening; Warning is the tinted box, only for
// something that went wrong or can't be done. Keep them apart (Arwin, 23 Dec).
const meta = { title: 'Messages/Note', component: Hint } satisfies Meta<typeof Hint>;
export default meta;
type Story = StoryObj<typeof meta>;

export const HintText: Story = { args: { children: 'Tap or drag the pin on the map.' } };
export const HintWithPlace: Story = { args: { children: <>Start near <b>Westhumble</b></> } };
export const WarningBox: Story = { args: { children: '' }, render: () => <Warning>Location is blocked for this site. Search for a place instead, or allow location in your browser settings.</Warning> };
export const Both: Story = {
  args: { children: '' },
  render: () => (<>
    <Hint>Nothing from that exact spot. These start nearby.</Hint>
    <Warning>No loop with under 10% tarmac from here. Try a spot nearer the hills.</Warning>
  </>),
};
