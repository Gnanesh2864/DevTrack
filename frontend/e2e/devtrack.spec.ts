import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { expect, test } from '@playwright/test';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const SCREENSHOTS_DIR = path.resolve(__dirname, '../../docs/screenshots');

const runStamp = process.env.E2E_RUN_ID || String(Math.floor(Date.now() / 60_000));
const primaryEmail = `qa_owner_${runStamp}@devtrack.dev`;
const invitedMemberEmail = `qa_member_${runStamp}@devtrack.dev`;

test.describe.serial('DevTrack Complete Master QA E2E Suite (Workflows A–I)', () => {
  test('Workflow A & B: Landing, registration validation/duplicate, logout, invalid/valid login, reload persistence & protected routes', async ({
    page,
  }) => {
    const errors: string[] = [];
    page.on('console', (msg) => {
      if (msg.type() === 'error' && !msg.text().includes('409') && !msg.text().includes('401')) {
        errors.push(msg.text());
      }
    });
    page.on('pageerror', (err) => errors.push(err.message));

    await page.setViewportSize({ width: 1440, height: 900 });
    await page.goto('/');
    await expect(page.getByRole('heading', { name: /calm issue tracking/i })).toBeVisible();
    await page.screenshot({ path: path.join(SCREENSHOTS_DIR, '01-landing-desktop.png'), fullPage: true });

    // Invalid registration validation
    await page.getByRole('link', { name: /get started/i }).click();
    await expect(page).toHaveURL(/\/register$/);
    await page.getByLabel(/full name/i).fill('QA Owner');
    await page.getByLabel(/work email/i).fill(primaryEmail);
    await page.getByLabel(/password/i).fill('weak');
    await page.getByRole('button', { name: /create account/i }).click();
    await expect(page.getByText(/at least 8 characters/i)).toBeVisible();

    // Valid registration
    await page.getByLabel(/job title/i).fill('QA Lead');
    await page.getByLabel(/password/i).fill('QaPass1234!');
    await Promise.all([
      page.waitForResponse((r) => r.url().includes('/auth/register') && r.status() === 201),
      page.getByRole('button', { name: /create account/i }).click(),
    ]);
    await expect(page).toHaveURL(/\/workspaces$/);
    await expect(page.getByRole('heading', { name: 'No workspaces yet' })).toBeVisible();

    // Logout & duplicate registration handling
    await page.getByRole('button', { name: /sign out/i }).click();
    await expect(page).toHaveURL(/\/login$/);

    await page.goto('/register');
    await page.getByLabel(/full name/i).fill('Dup User');
    await page.getByLabel(/work email/i).fill(primaryEmail);
    await page.getByLabel(/password/i).fill('QaPass1234!');
    await page.getByRole('button', { name: /create account/i }).click();
    await expect(page.getByRole('alert')).toContainText(/already exists/i);

    // Invalid login
    await page.goto('/login');
    await page.getByLabel(/email address/i).fill(primaryEmail);
    await page.getByLabel(/password/i).fill('WrongPassword9!');
    await page.getByRole('button', { name: /^sign in$/i }).click();
    await expect(page.getByRole('alert')).toContainText(/invalid email or password/i);

    // Valid login + hard reload session persistence
    await page.getByLabel(/password/i).fill('QaPass1234!');
    await Promise.all([
      page.waitForResponse((r) => r.url().includes('/auth/login') && r.status() === 200),
      page.getByRole('button', { name: /^sign in$/i }).click(),
    ]);
    await expect(page).toHaveURL(/\/dashboard$/);
    await page.reload();
    await expect(page).toHaveURL(/\/dashboard$/);
    await expect(page.getByRole('heading', { name: 'No workspace yet' })).toBeVisible();

    // Register invited member user separately via API for Workflow C
    const regResp = await page.request.post('http://127.0.0.1:5173/api/v1/auth/register', {
      data: {
        full_name: 'QA Teammate',
        email: invitedMemberEmail,
        password: 'MemberPass1!',
        job_title: 'Developer',
      },
    });
    expect(regResp.status()).toBe(201);

    // Logout & verify protected route redirect
    await page.getByRole('button', { name: /sign out/i }).click();
    await expect(page).toHaveURL(/\/login$/);
    await page.goto('/dashboard');
    await expect(page).toHaveURL(/\/login$/);

    expect(errors).toEqual([]);
  });

  test('Workflow C, D, E, F, G: Workspaces, projects, tasks, Kanban DnD + rollback, comments, search/filter & dashboard stats', async ({
    page,
  }) => {
    const errors: string[] = [];
    page.on('console', (msg) => {
      if (msg.type() === 'error' && !msg.text().includes('500')) {
        errors.push(msg.text());
      }
    });
    page.on('pageerror', (err) => errors.push(err.message));

    await page.setViewportSize({ width: 1440, height: 900 });
    await page.goto('/login');
    await page.getByLabel(/email address/i).fill(primaryEmail);
    await page.getByLabel(/password/i).fill('QaPass1234!');
    await page.getByRole('button', { name: /^sign in$/i }).click();
    await expect(page).toHaveURL(/\/dashboard$/);

    // Empty dashboard state before creating a workspace
    await expect(page.getByRole('heading', { name: 'No workspace yet' })).toBeVisible();

    // Workflow C: Create & edit workspace, invite & remove member
    await page.getByRole('link', { name: /create workspace/i }).click();
    await expect(page).toHaveURL(/\/workspaces$/);
    await page.getByRole('button', { name: /new workspace/i }).click();
    await page.getByLabel(/workspace name/i).fill('QA Launch Pad');
    await page.getByLabel(/description/i).fill('Initial workspace description');
    await page.getByRole('dialog').getByRole('button', { name: /^create workspace$/i }).click();
    await expect(page.getByRole('heading', { name: 'QA Launch Pad' })).toBeVisible();

    await page.getByTitle('Edit workspace').click();
    await page.getByLabel(/workspace name/i).fill('QA Launch Pad v2');
    await page.getByRole('dialog').getByRole('button', { name: /save changes/i }).click();
    await expect(page.getByRole('heading', { name: 'QA Launch Pad v2' })).toBeVisible();

    // Invite member on Team page & verify, then remove
    await page.getByRole('link', { name: /^team$/i }).first().click();
    await page.getByRole('button', { name: /invite member/i }).click();
    await page.getByLabel(/email address/i).fill(invitedMemberEmail);
    await page.getByRole('dialog').getByRole('button', { name: /add member/i }).click();
    await expect(page.getByText('QA Teammate')).toBeVisible();

    // Workflow D: Create, view, update, and delete a temporary project
    await page.getByRole('link', { name: /^projects$/i }).first().click();
    await page.getByRole('button', { name: /new project/i }).click();
    await page.getByLabel(/project name/i).fill('Disposable Proj');
    await page.getByLabel(/key \(optional\)/i).fill('TMP');
    await page.getByRole('dialog').getByRole('button', { name: /^create project$/i }).click();
    await expect(page.getByRole('link', { name: 'Disposable Proj' })).toBeVisible();

    await page.getByTitle('Delete project').first().click();
    await page.getByRole('dialog').getByRole('button', { name: /^delete$/i }).click();
    await expect(page.getByRole('link', { name: 'Disposable Proj' })).not.toBeVisible();

    // Create main project & update it from Project Detail
    await page.getByRole('button', { name: /new project/i }).click();
    await page.getByLabel(/project name/i).fill('Release V1');
    await page.getByLabel(/key \(optional\)/i).fill('REL');
    await page.getByRole('dialog').getByRole('button', { name: /^create project$/i }).click();
    await page.getByRole('link', { name: 'Release V1' }).click();
    await expect(page).toHaveURL(/\/projects\//);
    await page.getByRole('button', { name: /^edit$/i }).click();
    await page.getByRole('dialog').getByLabel(/description/i).fill('Updated release scope');
    await page.getByRole('dialog').getByRole('button', { name: /save changes/i }).click();
    await expect(page.getByText('Updated release scope')).toBeVisible();

    // Workflow E: Create 2 tasks from Kanban board
    await page.getByRole('link', { name: /kanban board/i }).first().click();
    await expect(page).toHaveURL(/\/board/);

    await page.getByRole('button', { name: /add task to todo/i }).click();
    await page.getByLabel(/task title/i).fill('Verify production readiness');
    await page.getByLabel(/description/i).fill('End-to-end Playwright workflow check');
    await page.getByLabel(/labels/i).fill('qa, release');
    await page.getByLabel(/due date/i).fill('2026-12-30');
    await Promise.all([
      page.waitForResponse((r) => r.url().includes('/api/v1/tasks') && r.request().method() === 'POST' && r.status() === 201),
      page.getByRole('dialog').getByRole('button', { name: /^create task$/i }).click(),
    ]);
    await expect(page.getByRole('link', { name: 'Verify production readiness' })).toBeVisible();

    await page.getByRole('button', { name: /add task to backlog/i }).click();
    await page.getByLabel(/task title/i).fill('Prepare release notes');
    await Promise.all([
      page.waitForResponse((r) => r.url().includes('/api/v1/tasks') && r.request().method() === 'POST' && r.status() === 201),
      page.getByRole('dialog').getByRole('button', { name: /^create task$/i }).click(),
    ]);
    await expect(page.getByRole('link', { name: 'Prepare release notes' })).toBeVisible();

    // Workflow F (part 1): Real Kanban drag-and-drop & reload persistence
    const card = page.locator('div[role="button"]', { hasText: 'REL-1' }).first();
    const doneCol = page.locator('div', { has: page.getByRole('heading', { name: 'Done', exact: true }) }).last();
    await Promise.all([
      page.waitForResponse((r) => r.url().includes('/move') && r.request().method() === 'PATCH' && r.status() === 200),
      card.dragTo(doneCol, { force: true }),
    ]);
    await page.reload();
    await expect(page.getByRole('link', { name: 'Verify production readiness' })).toBeVisible();

    // Workflow F (part 2): Optimistic update rollback when /move returns HTTP 500
    await page.route('**/api/v1/tasks/*/move', (route) =>
      route.fulfill({
        status: 500,
        contentType: 'application/json',
        body: JSON.stringify({ error: { code: 'INTERNAL_SERVER_ERROR', message: 'Simulated outage' } }),
      })
    );
    const card2 = page.locator('div[role="button"]', { hasText: 'REL-2' }).first();
    await card2.dragTo(doneCol, { force: true });
    await expect(page.getByText(/move failed/i)).toBeVisible();
    await page.unroute('**/api/v1/tasks/*/move');

    // Open Task Detail page -> edit title/desc, priority, status, assignee, comment + activity history
    await page.getByRole('link', { name: 'Verify production readiness' }).click();
    await expect(page).toHaveURL(/\/tasks\//);
    await expect(page.getByText('Activity History')).toBeVisible();
    await Promise.all([
      page.waitForResponse((r) => r.url().includes('/api/v1/tasks/') && r.request().method() === 'PATCH'),
      page.getByLabel('Priority').selectOption('critical'),
    ]).then(([res]) => expect(res.status()).toBe(200));
    await Promise.all([
      page.waitForResponse((r) => r.url().includes('/api/v1/tasks/') && r.request().method() === 'PATCH'),
      page.getByLabel('Status').selectOption('done'),
    ]).then(([res]) => expect(res.status()).toBe(200));
    await Promise.all([
      page.waitForResponse((r) => r.url().includes('/api/v1/tasks/') && r.request().method() === 'PATCH'),
      page.getByLabel('Assignee').selectOption({ label: 'QA Teammate' }),
    ]).then(([res]) => expect(res.status()).toBe(200));
    await page.getByPlaceholder(/write a comment/i).fill('Verified in Chromium E2E!');
    await Promise.all([
      page.waitForResponse((r) => r.url().includes('/api/v1/comments/tasks/') && r.status() === 201),
      page.getByRole('button', { name: /^comment$/i }).click(),
    ]);
    await expect(page.getByText('Verified in Chromium E2E!')).toBeVisible();
    await expect(page.getByText('Activity History')).toBeVisible();

    // Reload to confirm persistence
    await page.reload();
    await expect(page.getByLabel(/priority/i)).toHaveValue('critical');
    await expect(page.getByLabel(/status/i)).toHaveValue('done');
    await expect(page.getByText('Verified in Chromium E2E!')).toBeVisible();

    // Search & filter on Tasks page
    await page.getByRole('link', { name: /^tasks$/i }).first().click();
    const search = page.getByPlaceholder(/search title, description, or key/i);
    await search.fill('readiness');
    await search.press('Enter');
    await expect(page.getByRole('link', { name: 'Verify production readiness' })).toBeVisible();
    await expect(page.getByRole('link', { name: 'Prepare release notes' })).not.toBeVisible();

    // Workflow G: Dashboard updated stats
    await page.getByRole('link', { name: /^dashboard$/i }).first().click();
    await expect(page.getByText('QA Launch Pad v2').first()).toBeVisible();
    await expect(page.getByText('1/2 (50%)')).toBeVisible();

    // Remove invited member cleanly
    await page.getByRole('link', { name: /^team$/i }).first().click();
    await page.getByTitle('Remove member').last().click();
    await page.getByRole('dialog').getByRole('button', { name: /^remove$/i }).click();
    await expect(page.getByRole('dialog')).toBeHidden();
    await expect(page.getByText('QA Teammate', { exact: true })).toHaveCount(0);

    expect(errors).toEqual([]);
  });

  test('Workflow H & I: Profile, password change, role-based authorization checks & responsive screenshots', async ({
    page,
  }) => {
    const errors: string[] = [];
    page.on('console', (msg) => {
      if (msg.type() === 'error' && !msg.text().includes('401')) {
        errors.push(msg.text());
      }
    });
    page.on('pageerror', (err) => errors.push(err.message));

    // Workflow H: Profile update + avatar color + password change
    await page.setViewportSize({ width: 1440, height: 900 });
    await page.goto('/login');
    await page.getByLabel(/email address/i).fill(primaryEmail);
    await page.getByLabel(/password/i).fill('QaPass1234!');
    await page.getByRole('button', { name: /^sign in$/i }).click();
    await expect(page).toHaveURL(/\/dashboard$/);

    await page.getByRole('link', { name: /^profile$/i }).first().click();
    await page.getByLabel(/full name/i).fill('QA Owner Updated');
    await page.getByRole('button', { name: 'Select color #059669' }).click();
    await page.getByRole('button', { name: /save profile/i }).click();
    await expect(page.getByText('QA Owner Updated').first()).toBeVisible();

    await page.getByRole('link', { name: /^settings$/i }).first().click();
    await page.getByLabel(/current password/i).fill('QaPass1234!');
    await page.getByLabel(/new password/i).fill('QaPassNew99!');
    await Promise.all([
      page.waitForResponse((r) => r.url().includes('/change-password') && r.status() === 200),
      page.getByRole('button', { name: /update password/i }).click(),
    ]);
    await page.getByRole('button', { name: /sign out/i }).click();

    // Old password rejected, new password succeeds
    await page.getByLabel(/email address/i).fill(primaryEmail);
    await page.getByLabel(/password/i).fill('QaPass1234!');
    await page.getByRole('button', { name: /^sign in$/i }).click();
    await expect(page.getByRole('alert')).toContainText(/invalid email or password/i);

    await page.getByLabel(/password/i).fill('QaPassNew99!');
    await page.getByRole('button', { name: /^sign in$/i }).click();
    await expect(page).toHaveURL(/\/(dashboard|settings)$/);
    await page.goto('/dashboard');
    await expect(page).toHaveURL(/\/dashboard$/);

    // Workflow I: Verify Owner/Admin/Member backend authorization boundaries using demo accounts
    const ownerLogin = await page.request.post('http://127.0.0.1:5173/api/v1/auth/login', {
      data: { email: 'owner@devtrack.dev', password: 'Password123!' },
    });
    const adminLogin = await page.request.post('http://127.0.0.1:5173/api/v1/auth/login', {
      data: { email: 'admin@devtrack.dev', password: 'Password123!' },
    });
    const memberLogin = await page.request.post('http://127.0.0.1:5173/api/v1/auth/login', {
      data: { email: 'member@devtrack.dev', password: 'Password123!' },
    });
    const ownerToken = (await ownerLogin.json()).access_token as string;
    const adminToken = (await adminLogin.json()).access_token as string;
    const memberToken = (await memberLogin.json()).access_token as string;

    const wsList = await (
      await page.request.get('http://127.0.0.1:5173/api/v1/workspaces', {
        headers: { Authorization: `Bearer ${ownerToken}` },
      })
    ).json();
    const acmeWsId = wsList[0].id as string;

    // Member cannot create projects or delete workspace
    expect(
      (
        await page.request.post('http://127.0.0.1:5173/api/v1/projects', {
          headers: { Authorization: `Bearer ${memberToken}` },
          data: { workspace_id: acmeWsId, name: 'Unauthorized' },
        })
      ).status()
    ).toBe(403);
    expect(
      (
        await page.request.delete(`http://127.0.0.1:5173/api/v1/workspaces/${acmeWsId}`, {
          headers: { Authorization: `Bearer ${memberToken}` },
        })
      ).status()
    ).toBe(403);
    // Admin cannot delete owner's workspace
    expect(
      (
        await page.request.delete(`http://127.0.0.1:5173/api/v1/workspaces/${acmeWsId}`, {
          headers: { Authorization: `Bearer ${adminToken}` },
        })
      ).status()
    ).toBe(403);

    // Log in as demo Owner and capture crisp responsive screenshots
    await page.getByRole('button', { name: /sign out/i }).click();
    await page.getByRole('button', { name: /fill owner/i }).click();
    await page.getByRole('button', { name: /^sign in$/i }).click();
    await expect(page).toHaveURL(/\/dashboard$/);
    await expect(page.getByText('14-Day Task Activity')).toBeVisible();
    await page.screenshot({ path: path.join(SCREENSHOTS_DIR, '02-dashboard-desktop.png'), fullPage: true });

    await page.getByRole('link', { name: /kanban board/i }).first().click();
    await expect(page.getByText('CORE-1')).toBeVisible();
    await page.screenshot({ path: path.join(SCREENSHOTS_DIR, '03-kanban-desktop.png'), fullPage: true });

    await page.getByRole('link', { name: /implement argon2id password hashing/i }).click();
    await expect(page.getByText('Activity History')).toBeVisible();
    await page.screenshot({ path: path.join(SCREENSHOTS_DIR, '04-task-detail-desktop.png'), fullPage: true });

    await page.getByRole('link', { name: /^team$/i }).first().click();
    await expect(page.getByText('Priya Nair')).toBeVisible();
    await page.screenshot({ path: path.join(SCREENSHOTS_DIR, '05-team-desktop.png'), fullPage: true });

    await page.setViewportSize({ width: 768, height: 1024 });
    await page.goto('/dashboard');
    await expect(page.getByRole('heading', { name: 'Dashboard' })).toBeVisible();
    await page.screenshot({ path: path.join(SCREENSHOTS_DIR, '06-dashboard-tablet.png'), fullPage: true });

    await page.setViewportSize({ width: 390, height: 844 });
    await page.goto('/board');
    await expect(page.getByRole('heading', { name: 'Kanban Board' })).toBeVisible();
    await page.screenshot({ path: path.join(SCREENSHOTS_DIR, '07-kanban-mobile.png'), fullPage: true });

    // Not-found page
    await page.goto('/this-route-does-not-exist');
    await expect(page.getByText('Page not found')).toBeVisible();

    expect(errors).toEqual([]);
  });
});
