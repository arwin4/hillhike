import type { Meta, StoryObj } from '@storybook/react-vite';
import Finder from './Finder';
import { areas, loops, reliefs } from '../stories/fixtures';

const noop = () => {};
const data = { schema_version: 1, areas, reliefs, loops };
const meta = {
  title: 'Screens/Finder', component: Finder,
  args: { data, list: loops.map(l => ({ l, d: null })), mode: 'all', here: null, locating: 'idle', filters: { len: '', climb: [] }, bias: null,
    hovered: null, onLocate: noop, onPlace: noop, onSearchFocus: noop, onFilters: noop, onClear: noop, onPick: noop, onHover: noop,
    onOpenMake: noop, gen: null, hasHikes: true, shared: 'idle' },
} satisfies Meta<typeof Finder>;
export default meta;
type Story = StoryObj<typeof meta>;

export const Home: Story = {};
export const NearAPlace: Story = { args: { mode: 'near', here: { at: [-0.333, 51.232], label: 'Dorking', mine: false }, gen: 'around Dorking', list: loops.map((l, i) => ({ l, d: 3 + i * 4 })) } };
export const LocationBlocked: Story = { args: { locating: 'denied' } };
export const NoMatches: Story = { args: { list: [] } };
export const NoHikesHere: Story = { args: { mode: 'centre', hasHikes: false, gen: 'around Westhumble', here: null } };
export const TopPick: Story = { args: { pick: loops[0].id, list: loops.map((l, i) => ({ l: i === 0 ? { ...l, qwhy: ['No long straights', '2% tarmac'] } : l, d: null })) } };
export const WithYourHikes: Story = { args: { mine: [{ label: 'Dorking', at: [-0.333, 51.232], n: 5 }] } };
