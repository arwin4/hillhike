import type { Meta, StoryObj } from '@storybook/react-vite';
import LoopCard from './LoopCard';
import { loops, made, reliefOf } from '../stories/fixtures';

const meta = {
  title: 'Loops/LoopCard', component: LoopCard,
  decorators: [Story => <ol className="loops"><Story /></ol>],
  args: { d: null, hot: false, onPick: () => {}, onHover: () => {} },
} satisfies Meta<typeof LoopCard>;
export default meta;
type Story = StoryObj<typeof meta>;

export const CarPark: Story = { args: { l: loops[0], relief: reliefOf(loops[0]) } };
export const Station: Story = { args: { l: loops[1], relief: reliefOf(loops[1]) } };
export const WithDistance: Story = { args: { l: loops[0], relief: reliefOf(loops[0]), d: 12.4 } };
export const Hovered: Story = { args: { l: loops[2], relief: reliefOf(loops[2]), hot: true } };
export const MadeOnTheDevice: Story = { args: { l: made, relief: reliefOf(made) } };
