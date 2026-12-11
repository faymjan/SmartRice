/*
 * @Author: Xi Weidong
 * @Date: 2025-11-30 16:17:23
 * @LastEditors: Xi Weidong
 * @LastEditTime: 2025-11-30 17:24:34
 * @Description: 
 * @FilePath: \Cesium-Plugins\tprcjs-sdk-source\packages\core\cursor-animation\CursorAnimation.ts
 */
import {defined, DeveloperError, ScreenSpaceEventHandler, ScreenSpaceEventType, Viewer} from 'cesium';
//styles
//import './style.css';
import '../styles/CursorAnimation.css';
//assets
import CursorPNG from '@/components/ViewerMap/assets/cursor.png';

// 监听鼠标滚轮事件
let zoomTimeout;
//记录当前鼠标位置
const mousePosition = { x: 0, y: 0 };

class CursorAnimation {
    /**
     * @param {Viewer} viewer - The Cesium Viewer instance.
     */
    _viewer;
    /**
     * @param {ScreenSpaceEventHandler} _handler - The ScreenSpaceEventHandler for managing cursor events.
     */
    _handler;
    /**
     * @param {HTMLImageElement} _zoomCursorElement - The HTML element representing the zoom cursor.
     */
    _zoomCursorElement;
    /**
     * @param {boolean} _enabled - A flag indicating whether the cursor animation is enabled.
     */
    _enabled = true;


    get enabled() {
        return this._enabled;
    }
    set enabled(value) {
        this._enabled = value;
    }

    /**
     * 构造函数
     * @param {Viewer} viewer 
     */
    constructor(viewer) {
        if (!defined(viewer)) {
            throw new DeveloperError('viewer is required.');
        }
        this._viewer = viewer;
        this._handler = new ScreenSpaceEventHandler(this._viewer.canvas);
        //create img html element
        this._zoomCursorElement = this._createCursorElement();
        this._viewer.container.appendChild(this._zoomCursorElement);
        //start animation
        this.start();
    }


    /**
     * create zoom cursor html element
     * @returns {HTMLImageElement} HTMLImageElement
     */
    _createCursorElement() {
        const zoomCursor = document.createElement('img');
        zoomCursor.src = CursorPNG;
        zoomCursor.id = 'zoomCursor';
        zoomCursor.width = 32;
        zoomCursor.height = 32;
        zoomCursor.classList.add('zoom-cursor');
        return zoomCursor;
    }

    /**
     * Start the cursor animation.
     */
    start() {
        const viewer = this._viewer;
        const zoomCursor = this._zoomCursorElement;
        viewer.screenSpaceEventHandler.setInputAction((movement) => {
            if (!this.enabled) {
                return;
            }
            const endPosition = movement.endPosition;
            if (defined(endPosition)) {
                // 更新光标位置到鼠标位置
                zoomCursor.style.left = endPosition.x + 'px';
                zoomCursor.style.top = endPosition.y + 'px';
            }
        }, ScreenSpaceEventType.MOUSE_MOVE);
        viewer.screenSpaceEventHandler.setInputAction(() => {
            if (!this.enabled) {
                return;
            }
            //根据鼠标位置mousePosition显示光标
            if (!defined(mousePosition.x) || !defined(mousePosition.y)) {
                return;
            }

            // 显示光标
            zoomCursor.classList.add('visible');

            // 清除之前的定时器
            if (zoomTimeout) {
                clearTimeout(zoomTimeout);
            }

            // 设置定时器，在一段时间后隐藏光标
            zoomTimeout = setTimeout(() => {
                zoomCursor.classList.remove('visible');
            }, 300);
        }, ScreenSpaceEventType.WHEEL);
    }

    /**
     * Stop the cursor animation.
     */
    stop() {
        this._handler.removeInputAction(ScreenSpaceEventType.MOUSE_MOVE);
        this._handler.removeInputAction(ScreenSpaceEventType.WHEEL);
    }

    isDestroyed() {
        return !defined(this._viewer);
    }

    /**
     * Destroy the CursorAnimation instance and release resources.
     */
    destroy() {
        this.stop();
        this._handler.destroy();
        this._viewer = undefined;
    }
}

export default CursorAnimation;