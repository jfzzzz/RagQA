import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';

import Chat from './index';

const renderChatPage = () => {
  const client = new QueryClient({
    defaultOptions: {
      queries: { retry: false },
    },
  });

  return render(
    <MemoryRouter>
      <QueryClientProvider client={client}>
        <Chat />
      </QueryClientProvider>
    </MemoryRouter>
  );
};

const streamBody = [
  'event: message_start\ndata: {"conversation_id":"conv-1","user_message_id":"user-1"}\n\n',
  'event: token\ndata: {"text":"差旅审批需要部门负责人确认"}\n\n',
  'event: token\ndata: {"text":" [S1]"}\n\n',
  'event: citation\ndata: {"source_id":"S1","document_title":"travel-policy.pdf","source_label":"差旅制度-P2","snippet":"差旅审批需要部门负责人确认。","chunk_id":"chunk-1"}\n\n',
  'event: message_end\ndata: {"message_id":"assistant-1"}\n\n',
].join('');

describe('Chat page', () => {
  beforeEach(() => {
    vi.spyOn(globalThis, 'fetch').mockImplementation((
      input: Parameters<typeof fetch>[0],
      init?: Parameters<typeof fetch>[1]
    ) => {
      const url = String(input);

      if (url.endsWith('/api/knowledge-bases')) {
        return Promise.resolve(
          new Response(
            JSON.stringify({
              code: 0,
              data: [
                {
                  id: 'kb-1',
                  name: '员工制度库',
                  description: 'test',
                  status: 'active',
                  created_at: '2026-04-02T00:00:00Z',
                  updated_at: '2026-04-02T00:00:00Z',
                },
              ],
              msg: 'ok',
            })
          )
        );
      }

      if (url.endsWith('/api/conversations') && (!init || init.method === 'GET')) {
        return Promise.resolve(
          new Response(JSON.stringify({ code: 0, data: [], msg: 'ok' }))
        );
      }

      if (url.endsWith('/api/conversations') && init?.method === 'POST') {
        return Promise.resolve(
          new Response(
            JSON.stringify({
              code: 0,
              data: {
                id: 'conv-1',
                title: null,
                created_at: '2026-04-02T00:00:00Z',
                updated_at: '2026-04-02T00:00:00Z',
                scope: {
                  id: 'scope-1',
                  knowledge_base_id: 'kb-1',
                  is_active: true,
                  created_at: '2026-04-02T00:00:00Z',
                },
              },
              msg: 'ok',
            })
          )
        );
      }

      if (url.endsWith('/api/chat/stream')) {
        return Promise.resolve(
          new Response(streamBody, {
            headers: {
              'Content-Type': 'text/event-stream',
            },
          })
        );
      }

      return Promise.reject(new Error(`Unhandled fetch: ${url}`));
    });
  });

  it('renders streamed tokens and opens citation preview', async () => {
    renderChatPage();

    const select = await screen.findByLabelText('知识库');
    fireEvent.change(select, { target: { value: 'kb-1' } });

    fireEvent.change(screen.getByPlaceholderText(/输入你的问题/), {
      target: { value: '差旅审批需要谁确认？' },
    });
    fireEvent.click(screen.getByRole('button', { name: /发送/i }));

    await screen.findByText(/差旅审批需要部门负责人确认/);
    const citationButton = await screen.findByRole('button', { name: /S1 · 差旅制度-P2/ });
    fireEvent.click(citationButton);

    await waitFor(() => {
      expect(screen.getByText('travel-policy.pdf')).toBeTruthy();
      expect(screen.getByText('差旅制度-P2')).toBeTruthy();
      expect(screen.getByText('差旅审批需要部门负责人确认。')).toBeTruthy();
    });
  });
});
