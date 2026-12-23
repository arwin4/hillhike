import { StrictMode } from 'react';
import { createRoot } from 'react-dom/client';
import '@fontsource-variable/bricolage-grotesque';
import './styles/tokens.css';
import './styles/base.css';
import './styles/glass.css';
import { glassOn } from './model';
import App from './App';

if (glassOn) document.documentElement.classList.add('glass');

createRoot(document.getElementById('root')!).render(<StrictMode><App /></StrictMode>);
