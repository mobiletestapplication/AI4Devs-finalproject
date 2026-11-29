import { StrictMode } from 'react';
import { createRoot } from 'react-dom/client';

import './shared/ui/base.css';

import { App } from './app/App';

const raiz = document.getElementById('root');
if (!raiz) {
  throw new Error('No existe el elemento #root');
}

createRoot(raiz).render(
  <StrictMode>
    <App />
  </StrictMode>,
);
