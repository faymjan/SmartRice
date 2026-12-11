export interface GeoNavMouseInfo {
  longitude: number;
  latitude: number;
  altitude: number;
}

export interface GeoNavState {
  longitude: string;
  latitude: string;
  altitude: string;
  level: string;
  heading: string;
  pitch: string;
  cameraHeight: string;
  frameRate: string;
}

export default class GeoNavViewModel {
  private _state: GeoNavState = {
    longitude: "0.000000",
    latitude: "0.000000",
    altitude: "0.00",
    level: "0",
    heading: "0.00",
    pitch: "0.00",
    cameraHeight: "0.00",
    frameRate: "0"
  };

  get state(): GeoNavState {
    return this._state;
  }

  updateMouse(info: GeoNavMouseInfo): void {
    this._state.longitude = (info.longitude || 0).toFixed(6);
    this._state.latitude = (info.latitude || 0).toFixed(6);
    this._state.altitude = (info.altitude || 0).toFixed(2);
  }

  updateCamera(params: {
    level: number;
    heading: number;
    pitch: number;
    cameraHeight: number;
  }): void {
    this._state.level = String(params.level || 0);
    this._state.heading = (params.heading || 0).toFixed(2);
    this._state.pitch = (params.pitch || 0).toFixed(2);
    this._state.cameraHeight = (params.cameraHeight || 0).toFixed(2);
  }

  updateFps(fps: number): void {
    this._state.frameRate = String(fps || 0);
  }
}

