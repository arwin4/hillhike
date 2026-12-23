import type { Meta, StoryObj } from '@storybook/react-vite';
import Detail from './Detail';
import { detail, loops, made, reliefs } from '../stories/fixtures';

const meta = {
  title: 'Screens/Detail', component: Detail,
  args: { loop: loops[0], detail, away: 18, reliefs, onBack: () => {} },
} satisfies Meta<typeof Detail>;
export default meta;
type Story = StoryObj<typeof meta>;

export const Loop: Story = {};
export const LoadingProfile: Story = { args: { detail: null } };
export const MadeOnTheDevice: Story = { args: { loop: made, detail: { id: made.id, line: made.line, ele: made.ele }, away: null } };
