import { StrictMode } from 'react';
import { createRoot } from 'react-dom/client';
import '@fontsource-variable/bricolage-grotesque';
import './styles/tokens.css';
import './styles/base.css';
import App from './App';
// after the components' own CSS: the glass look overrides their solid fills
import './styles/glass.css';


createRoot(document.getElementById('root')!).render(<StrictMode><App /></StrictMode>);
