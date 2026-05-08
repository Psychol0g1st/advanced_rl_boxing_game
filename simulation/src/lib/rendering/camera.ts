import { CONFIG } from '$lib/arena/Config';
import { THEME } from './theme';
import { FreeCamera, Vector3 } from '@babylonjs/core';

export function fitCamera(camera: any, width: number, height: number) {
  const { margin } = THEME.camera;
  const viewRadius = CONFIG.ringRadius + margin;
  const aspect = width / Math.max(1, height);

  if (aspect >= 1) {
    camera.orthoTop = viewRadius;
    camera.orthoBottom = -viewRadius;
    camera.orthoLeft = -viewRadius * aspect;
    camera.orthoRight = viewRadius * aspect;
  } else {
    camera.orthoLeft = -viewRadius;
    camera.orthoRight = viewRadius;
    camera.orthoTop = viewRadius / aspect;
    camera.orthoBottom = -viewRadius / aspect;
  }
}

export function createCamera(scene: any) {
  const camera = new FreeCamera('camera', new Vector3(0, THEME.camera.height, 0), scene);
  camera.upVector = new Vector3(0, 0, 1);
  camera.setTarget(Vector3.Zero());
  camera.mode = FreeCamera.ORTHOGRAPHIC_CAMERA;
  camera.minZ = THEME.camera.minZ;
  camera.maxZ = THEME.camera.maxZ;
  return camera;
}
