import { Action } from '$lib/types';

const GAME_KEYS = [
  'KeyW', 'KeyA', 'KeyS', 'KeyD', 'KeyQ', 'KeyE', 'KeyZ', 'KeyC', 'KeyR',
  'ArrowUp', 'ArrowDown', 'ArrowLeft', 'ArrowRight',
  'KeyN', 'KeyM', 'Comma', 'Period', 'Space', 'ShiftRight'
];

export function isGameKey(code: string): boolean {
  return GAME_KEYS.includes(code);
}

export class InputHandler {
  private pressedKeys = new Set<string>();
  private keyDownHandler?: (e: KeyboardEvent) => void;
  private keyUpHandler?: (e: KeyboardEvent) => void;

  constructor() {
    this.keyDownHandler = (e) => this.onKeyDown(e);
    this.keyUpHandler = (e) => this.onKeyUp(e);
    window.addEventListener('keydown', this.keyDownHandler);
    window.addEventListener('keyup', this.keyUpHandler);
  }

  private onKeyDown(e: KeyboardEvent) {
    if (isGameKey(e.code)) {
      e.preventDefault();
      this.pressedKeys.add(e.code);
    }
  }

  private onKeyUp(e: KeyboardEvent) {
    if (isGameKey(e.code)) {
      e.preventDefault();
      this.pressedKeys.delete(e.code);
    }
  }

  actionFromKeys(fighter: 'alfa' | 'beta'): Action {
    const map = fighter === 'alfa'
      ? { fw: 'KeyW', bw: 'KeyS', l: 'KeyA', r: 'KeyD', sl: 'KeyZ', sr: 'KeyC', pl: 'KeyQ', pr: 'KeyE', block: 'KeyR' }
      : { fw: 'ArrowUp', bw: 'ArrowDown', l: 'ArrowLeft', r: 'ArrowRight', sl: 'Comma', sr: 'Period', pl: 'KeyN', pr: 'KeyM', block: 'ShiftRight' };

    if (this.pressedKeys.has(map.block)) return Action.Block;
    if (this.pressedKeys.has(map.pl)) return Action.PunchLeft;
    if (this.pressedKeys.has(map.pr)) return Action.PunchRight;

    const fw = this.pressedKeys.has(map.fw);
    const bw = this.pressedKeys.has(map.bw);
    const tl = this.pressedKeys.has(map.l);
    const tr = this.pressedKeys.has(map.r);

    if (fw && tl) return Action.MoveForwardTurnLeft;
    if (fw && tr) return Action.MoveForwardTurnRight;
    if (bw && tl) return Action.MoveBackwardTurnLeft;
    if (bw && tr) return Action.MoveBackwardTurnRight;
    if (fw) return Action.MoveForward;
    if (bw) return Action.MoveBackward;
    if (tl) return Action.TurnLeft;
    if (tr) return Action.TurnRight;
    if (this.pressedKeys.has(map.sl)) return Action.MoveLeft;
    if (this.pressedKeys.has(map.sr)) return Action.MoveRight;
    return Action.Idle;
  }

  hasKey(code: string): boolean {
    return this.pressedKeys.has(code);
  }

  dispose() {
    if (this.keyDownHandler) window.removeEventListener('keydown', this.keyDownHandler);
    if (this.keyUpHandler) window.removeEventListener('keyup', this.keyUpHandler);
  }
}
