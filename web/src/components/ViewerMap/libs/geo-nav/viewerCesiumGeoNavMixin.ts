import { Viewer } from "cesium";
import GeoNav from "./GeoNav";
import "./GeoNav.css";

declare module "cesium" {
  interface Viewer {
    geoNavWidget?: GeoNav;
  }
}

const viewerCesiumGeoNavMixin = (viewer: Viewer) => {
  const container = document.createElement("div");
  container.className = "cesium-viewer-geoNavContainer";
  viewer.container.appendChild(container);

  const geoNav = new GeoNav(container, viewer);
  viewer.geoNavWidget = geoNav;
};

export default viewerCesiumGeoNavMixin;

