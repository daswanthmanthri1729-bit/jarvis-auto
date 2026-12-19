import { describe, expect, it } from 'vitest';
import { confirmText, parsePhoneCommand, type Contact } from './phone';

const C: Contact[] = [
  { name: 'Mom', number: '+919876543210' },
  { name: 'Ravi Kumar', number: '+919123456789' },
  { name: 'Ravi Shah', number: '+919000000000' },
];

describe('parsePhoneCommand', () => {
  it('finds who and what', () => {
    expect(parsePhoneCommand('Ultron, WhatsApp Mom saying I will be late.', C)).toEqual({
      kind: 'whatsapp', name: 'Mom', number: '+919876543210', message: 'I will be late',
    });
    expect(parsePhoneCommand('text Ravi Kumar on my way', C)).toMatchObject({ kind: 'sms', name: 'Ravi Kumar', message: 'on my way' });
    expect(parsePhoneCommand('call 98765 43210', C)).toMatchObject({ kind: 'call', number: '9876543210' });
    expect(parsePhoneCommand('send a whatsapp message to mom hi', C)).toMatchObject({ kind: 'whatsapp', message: 'hi' });
  });
  it('asks when unsure', () => {
    expect(parsePhoneCommand('call Ravi', C)).toMatch(/more than one Ravi/);
    expect(parsePhoneCommand('call Priya', C)).toMatch(/couldn't find Priya/);
    expect(parsePhoneCommand('text Mom', C)).toBe('What should the message say?');
    expect(parsePhoneCommand("what's the weather", C)).toBeNull();
  });
  it('reads it back before doing it', () => {
    expect(confirmText({ kind: 'sms', name: 'Mom', number: 'x', message: 'hi' })).toMatch(/text Mom: “hi”\. Say yes/);
  });
});
