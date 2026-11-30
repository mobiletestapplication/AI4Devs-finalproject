import { render, screen, within } from '@testing-library/react';

import { App } from './App';

describe('App', () => {
  afterEach(() => vi.unstubAllGlobals());

  it('muestra la marca, la sección actual, el aviso legal y el formulario de importación', async () => {
    vi.stubGlobal('fetch', vi.fn(() => Promise.resolve(new Response('[]', { status: 200 }))));
    render(<App />);
    await screen.findByText(/Carga tu fichero de posiciones/);

    const cabecera = screen.getByRole('banner');
    expect(within(cabecera).getByText('trAIde')).toBeInTheDocument();
    expect(within(cabecera).getByText('Cartera')).toHaveAttribute('aria-current', 'page');
    expect(screen.getByRole('note')).toHaveTextContent(
      'Las señales son orientativas y no constituyen asesoramiento financiero',
    );
    expect(screen.getByRole('heading', { level: 1, name: 'Importar la cartera' })).toBeInTheDocument();
  });
});
