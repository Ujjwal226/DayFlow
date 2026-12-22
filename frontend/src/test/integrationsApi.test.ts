import { describe, it, expect, vi, beforeEach } from 'vitest';
import { integrationsApi } from '../api/integrations';
import { apiClient } from '../api/client';

vi.mock('../api/client', () => ({
  apiClient: {
    get: vi.fn(),
    post: vi.fn(),
    patch: vi.fn(),
    delete: vi.fn(),
  },
}));

describe('integrationsApi endpoint prefixes', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    vi.mocked(apiClient.get).mockResolvedValue({ data: {} });
    vi.mocked(apiClient.post).mockResolvedValue({ data: {} });
    vi.mocked(apiClient.patch).mockResolvedValue({ data: {} });
    vi.mocked(apiClient.delete).mockResolvedValue({ data: {} });
  });

  it('uses /api/v1/integrations prefix for Google Calendar, Email, Automations, and Insights endpoints', async () => {
    await integrationsApi.getGoogleAuthUrl();
    await integrationsApi.submitGoogleCallback('code-1', 'state-1');
    await integrationsApi.getGoogleConnection();
    await integrationsApi.listGoogleCalendars();
    await integrationsApi.selectGoogleCalendar('cal-1', 'Work');
    await integrationsApi.syncGoogleCalendar();
    await integrationsApi.disconnectGoogleCalendar();
    await integrationsApi.listGoogleConflicts('PENDING');
    await integrationsApi.resolveGoogleConflict('conf-1', 'KEEP_LOCAL');
    await integrationsApi.getEmailDeliveries(25);
    await integrationsApi.sendTestEmail('qa@example.com', 'Sub', 'Body');
    await integrationsApi.getAutomationRules();
    await integrationsApi.createAutomationRule({ name: 'Rule' });
    await integrationsApi.updateAutomationRule('rule-1', { name: 'Updated' });
    await integrationsApi.deleteAutomationRule('rule-1');
    await integrationsApi.getAutomationExecutions(10);
    await integrationsApi.getInsightsDashboard();
    await integrationsApi.dismissRecommendation('rec-1');

    const getUrls = vi.mocked(apiClient.get).mock.calls.map((c) => c[0]);
    const postUrls = vi.mocked(apiClient.post).mock.calls.map((c) => c[0]);
    const patchUrls = vi.mocked(apiClient.patch).mock.calls.map((c) => c[0]);
    const deleteUrls = vi.mocked(apiClient.delete).mock.calls.map((c) => c[0]);

    const allUrls = [...getUrls, ...postUrls, ...patchUrls, ...deleteUrls];
    expect(allUrls).toHaveLength(18);
    for (const url of allUrls) {
      expect(url).toMatch(/^\/api\/v1\/integrations\//);
    }
  });
});
