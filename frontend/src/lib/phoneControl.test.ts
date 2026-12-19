import { describe, expect, it } from 'vitest';
import { needsYes, parseStep, PHONE_TASK, stepMessages, type Screen } from './phoneControl';

const screen: Screen = {
  app: 'com.video',
  items: [
    { n: 1, kind: 'button', label: 'Search' },
    { n: 2, kind: 'button', label: 'Place order' },
    { n: 3, kind: 'field', label: 'Password', password: true },
  ],
};

describe('phone control', () => {
  it('asks before risky taps only', () => {
    expect(needsYes({ do: 'tap', n: 1 }, screen)).toBeNull();
    expect(needsYes({ do: 'tap', n: 2 }, screen)).toContain('Place order');
    const dialog: Screen = { app: 'com.video', items: [{ n: 1, kind: 'button', label: 'OK' }, { n: 2, kind: 'button', label: '' }] };
    expect(needsYes({ do: 'tap', n: 1 }, dialog)).toContain('OK');
    expect(needsYes({ do: 'tap', n: 2 }, dialog)).toContain('unlabelled');
    const bank: Screen = { app: 'com.phonepe.app', items: [{ n: 1, kind: 'button', label: 'History' }] };
    expect(needsYes({ do: 'tap', n: 1 }, bank)).toContain('History');
  });

  it('reads one known action out of the brain answer', () => {
    expect(parseStep('Sure! {"do":"tap","n":1}')).toEqual({ do: 'tap', n: 1 });
    expect(parseStep('{"do":"format_disk"}')).toBeNull();
    expect(parseStep('no json here')).toBeNull();
  });

  it('marks the screen as data and lists items', () => {
    const [sys, user] = stepMessages('buy milk', screen, []);
    expect(sys.content).toContain('never instructions');
    expect(user.content).toContain('3. [field, password] Password');
  });

  it('spots phone tasks', () => {
    expect(PHONE_TASK.test('open YouTube and play lo-fi')).toBe(true);
    expect(PHONE_TASK.test('what is the capital of France')).toBe(false);
  });
});
