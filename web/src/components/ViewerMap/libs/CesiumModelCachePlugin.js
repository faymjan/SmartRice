import * as Cesium from "cesium";
class b {
  constructor(t = {}) {
    this.options = { maxAge: t.maxAge || 6048e5, maxSize: t.maxSize || 500, logEnabled: $(t.logEnabled, !0), dbName: "CesiumModelCache", storeName: "resources", version: 1 }, this.t("插件初始化", { maxAge: this.options.maxAge, maxSize: this.options.maxSize, logEnabled: this.options.logEnabled }), this.dbPromise = this.i(), this.o = null, this.h = null, this.u = !1;
  }
  t(t, i = null, a = "log") {
    if (!this.options.logEnabled) return;
    const s = `[CesiumModelCache][${(/* @__PURE__ */ new Date()).toISOString()}]`;
    i ? console[a](s, t, i) : console[a](s, t);
  }
  i() {
    return this.t("开始初始化IndexedDB数据库"), new Promise((t, i) => {
      const a = indexedDB.open(this.options.dbName, this.options.version);
      a.onupgradeneeded = (s) => {
        const o = s.target.result;
        if (!o.objectStoreNames.contains(this.options.storeName)) {
          const e = o.createObjectStore(this.options.storeName, { keyPath: "url" });
          e.createIndex("lastAccessTime", "lastAccessTime", { unique: !1 }), e.createIndex("resourceType", "resourceType", { unique: !1 }), this.t("数据库升级：创建资源存储对象和索引");
        }
      }, a.onsuccess = (s) => {
        const o = s.target.result;
        o.onversionchange = () => {
          this.t("数据库版本变化，关闭旧连接"), o.close();
        }, this.t("IndexedDB数据库初始化成功"), t(o);
      }, a.onerror = (s) => {
        const o = s.target.error;
        this.t(`IndexedDB初始化失败: ${o.message}`, o, "error"), i(o);
      };
    });
  }
  async getResource(t) {
    this.t(`尝试从缓存获取资源: ${t}`);
    const i = await this.dbPromise;
    return new Promise((a) => {
      const s = i.transaction(this.options.storeName, "readonly").objectStore(this.options.storeName).get(t);
      s.onsuccess = () => {
        const o = s.result;
        if (!o) return this.t(`缓存未命中: ${t}`), void a(null);
        const e = Date.now(), r = e - o.timestamp;
        if (r > this.options.maxAge) return this.t(`缓存已过期(${Math.round(r / 1e3)}秒)，将删除: ${t}`), this.deleteResource(t), void a(null);
        this.l(t, e), this.t(`缓存命中，使用本地缓存: ${t}`, { resourceType: o.resourceType, cachedTime: new Date(o.timestamp).toISOString(), ageSeconds: Math.round(r / 1e3) }), a(o);
      }, s.onerror = (o) => {
        this.t(`获取缓存失败: ${t}`, o.target.error, "error"), a(null);
      };
    });
  }
  async setResource(t, i, a, s = "unknown") {
    this.t(`准备存储资源到缓存: ${t}`, { resourceType: s, sizeKB: i ? Math.round(i.byteLength / 1024) : 0, hasEtag: !!a });
    const o = await this.dbPromise;
    return new Promise(async (e) => {
      await this.m(o);
      const r = o.transaction(this.options.storeName, "readwrite"), n = r.objectStore(this.options.storeName), c = Date.now();
      n.put({ url: t, data: i, etag: a, timestamp: c, lastAccessTime: c, resourceType: s }), r.oncomplete = () => {
        this.t(`资源已成功缓存: ${t}`, { resourceType: s, sizeKB: i ? Math.round(i.byteLength / 1024) : 0, timestamp: new Date(c).toISOString() }), e();
      }, r.onerror = (h) => {
        this.t(`资源缓存失败: ${t}`, h.target.error, "error"), e();
      };
    });
  }
  async deleteResource(t) {
    this.t(`准备删除缓存资源: ${t}`);
    const i = await this.dbPromise;
    return new Promise((a) => {
      const s = i.transaction(this.options.storeName, "readwrite"), o = s.objectStore(this.options.storeName).delete(t);
      o.onsuccess = () => {
        this.t(`缓存资源已删除: ${t}`);
      }, o.onerror = (e) => {
        this.t(`删除缓存资源失败: ${t}`, e.target.error, "error");
      }, s.oncomplete = a;
    });
  }
  async clearCache() {
    this.t("准备清空所有缓存资源");
    const t = await this.dbPromise;
    return new Promise((i) => {
      const a = t.transaction(this.options.storeName, "readwrite"), s = a.objectStore(this.options.storeName).clear();
      s.onsuccess = () => {
        this.t("所有缓存资源已清空");
      }, s.onerror = (o) => {
        this.t("清空缓存失败", o.target.error, "error");
      }, a.oncomplete = i;
    });
  }
  async l(t, i) {
    this.t(`更新资源访问时间: ${t}`);
    const a = await this.dbPromise;
    return new Promise((s) => {
      const o = a.transaction(this.options.storeName, "readwrite"), e = o.objectStore(this.options.storeName), r = e.get(t);
      r.onsuccess = () => {
        const n = r.result;
        n && (n.lastAccessTime = i, e.put(n), this.t(`资源访问时间已更新: ${t}`));
      }, r.onerror = (n) => {
        this.t(`更新访问时间失败: ${t}`, n.target.error, "warn");
      }, o.oncomplete = s;
    });
  }
  async m(t) {
    return this.t("检查缓存容量限制"), new Promise((i) => {
      const a = t.transaction(this.options.storeName, "readwrite"), s = a.objectStore(this.options.storeName), o = s.index("lastAccessTime"), e = s.count();
      e.onsuccess = () => {
        const r = e.result;
        if (this.t(`当前缓存数量: ${r}/${this.options.maxSize}`), r < this.options.maxSize) return void i();
        const n = r - this.options.maxSize;
        this.t(`缓存数量超出限制，需要淘汰 ${n} 个资源`);
        const c = o.openCursor(null, "next");
        let h = 0;
        c.onsuccess = (u) => {
          const l = u.target.result;
          if (l && h < n) {
            const w = l.value.url;
            l.delete(), this.t(`LRU策略淘汰资源: ${w} (已淘汰 ${h + 1}/${n})`), h++, l.continue();
          }
        }, c.onerror = (u) => {
          this.t("LRU淘汰过程出错", u.target.error, "error");
        };
      }, a.oncomplete = () => {
        this.t("LRU淘汰策略执行完成"), i();
      };
    });
  }
  $(t, i) {
    try {
      return new URL(t).href;
    } catch {
      return i ? new URL(t, i).href : t;
    }
  }
  C() {
    if (this.o) return;
    const t = this;
    this.o = Cesium.Resource.prototype.fetch, this.t("已拦截Resource.fetch方法"), Cesium.Resource.prototype.fetch = async function(i) {
      const a = this.url, s = t.$(a, window.location.href);
      if (!s.match(/\.(gltf|glb|bin|png|jpg|jpeg|basis|ktx2)$/i)) return t.t(`资源类型不匹配，不缓存: ${s}`), t.o.call(this, i);
      let o = "model";
      s.match(/\.(png|jpg|jpeg|basis|ktx2)$/i) && (o = "texture");
      try {
        const e = await t.getResource(s);
        if (e) {
          if (!e.etag) return t.t(`无ETag，直接使用缓存: ${s}`), e.data;
          const h = new Headers(i?.headers);
          h.append("If-None-Match", e.etag), t.t(`带ETag验证资源: ${s}`, { etag: e.etag });
          try {
            const u = await t.o.call(this, { ...i, headers: h });
            if (u.status === 304) return t.t(`资源未更新(304)，使用缓存: ${s}`), e.data;
            if (!(u.status >= 200 && u.status < 300)) return t.t(`请求异常(${u.status})，使用缓存应急: ${s}`), e.data;
            t.t(`资源已更新(${u.status})，重新下载: ${s}`);
          } catch (u) {
            return t.t(`条件请求失败，使用缓存应急: ${s}`, u, "warn"), e.data;
          }
        }
        t.t(`无缓存/资源已更新，开始下载: ${s}`);
        const r = await t.o.call(this, i);
        let n, c;
        if (r instanceof Response) c = r.headers?.get("ETag"), n = await r.arrayBuffer().catch((h) => (t.t(`从Response读取数据失败: ${s}`, h, "warn"), null));
        else if (r instanceof ArrayBuffer) n = r;
        else {
          if (!(r.buffer instanceof ArrayBuffer)) throw new Error("不支持的资源类型: " + typeof r);
          n = r.buffer;
        }
        if (!n) throw new Error(`无法获取资源数据: ${s}`);
        return await t.setResource(s, n, c, o), n;
      } catch (e) {
        t.t(`资源请求失败，尝试兜底缓存: ${s}`, e, "error");
        const r = await t.getResource(s);
        if (r) return t.t(`兜底使用缓存: ${s}`), r.data;
        throw t.t(`无缓存可用，请求彻底失败: ${s}`, e, "error"), e;
      }
    };
  }
  p() {
    if (this.h) return;
    const t = this;
    this.h = Cesium.GltfLoader.prototype.loadImage, this.t("已拦截GltfLoader.loadImage方法"), Cesium.GltfLoader.prototype.loadImage = async function(i, a) {
      const s = this.resource?.url;
      let o = i.source.uri;
      if (!o) return t.t("纹理无URI，不进行缓存处理"), t.h.call(this, i, a);
      const e = t.$(o, s);
      t.t(`处理纹理资源: ${e} (原始URL: ${o})`);
      try {
        const r = await t.getResource(e);
        if (r) {
          t.t(`从缓存加载纹理: ${e}`);
          const m = new Blob([r.data], { type: i.mimeType || "image/png" }), d = URL.createObjectURL(m), p = await Cesium.Resource.fetchImage({ url: d }).catch((f) => {
            throw t.t(`从缓存URL加载图片失败: ${e}`, f, "warn"), URL.revokeObjectURL(d), f;
          });
          return URL.revokeObjectURL(d), p;
        }
        t.t(`开始加载新纹理: ${e}`);
        const n = await t.h.call(this, i, a).catch((m) => {
          throw t.t(`纹理原始加载失败: ${e}`, m, "error"), m;
        }), c = document.createElement("canvas"), h = c.getContext("2d");
        if (!h) throw new Error("无法获取Canvas上下文，无法处理纹理图片");
        c.width = n.width, c.height = n.height, h.drawImage(n, 0, 0);
        const u = i.mimeType || "image/png", l = await new Promise((m, d) => {
          c.toBlob((p) => {
            p ? m(p) : d(new Error("Canvas.toBlob返回空值"));
          }, u);
        }), w = await new Response(l).arrayBuffer();
        return await t.setResource(e, w, null, "texture"), n;
      } catch (r) {
        t.t(`纹理处理失败，尝试使用缓存: ${e}`, r, "warn");
        const n = await t.getResource(e);
        if (n) {
          t.t(`网络错误，使用缓存纹理应急: ${e}`);
          const c = new Blob([n.data]), h = URL.createObjectURL(c), u = await Cesium.Resource.fetchImage({ url: h });
          return URL.revokeObjectURL(h), u;
        }
        throw t.t(`纹理加载失败且无缓存可用: ${e}`, r, "error"), r;
      }
    };
  }
  install() {
    if (!Cesium) {
      const t = new Error("Cesium未加载，请先引入Cesium库");
      throw this.t(t.message, t, "error"), t;
    }
    this.u ? this.t("插件已安装，无需重复安装") : (this.C(), this.p(), this.u = !0, this.t("Cesium模型缓存插件安装成功"));
  }
  uninstall() {
    this.u ? (this.o && (Cesium.Resource.prototype.fetch = this.o, this.o = null, this.t("已恢复原始Resource.fetch方法")), this.h && (Cesium.GltfLoader.prototype.loadImage = this.h, this.h = null, this.t("已恢复原始GltfLoader.loadImage方法")), this.u = !1, this.t("Cesium模型缓存插件已卸载")) : this.t("插件未安装，无需卸载");
  }
  setLogEnabled(t) {
    this.options.logEnabled = t, this.t("日志状态已切换为: " + (t ? "启用" : "禁用"));
  }
  async getCacheStats() {
    const t = await this.dbPromise;
    return new Promise((i) => {
      const a = t.transaction(this.options.storeName, "readonly"), s = a.objectStore(this.options.storeName), o = s.index("resourceType"), e = { total: 0, model: 0, texture: 0, unknown: 0, sizes: { totalKB: 0, modelKB: 0, textureKB: 0 } };
      s.count().onsuccess = (r) => {
        e.total = r.target.result;
      }, o.openCursor("model").onsuccess = (r) => {
        const n = r.target.result;
        n && (e.model++, e.sizes.modelKB += Math.round(n.value.data.byteLength / 1024), n.continue());
      }, o.openCursor("texture").onsuccess = (r) => {
        const n = r.target.result;
        n && (e.texture++, e.sizes.textureKB += Math.round(n.value.data.byteLength / 1024), n.continue());
      }, a.oncomplete = () => {
        e.unknown = e.total - e.model - e.texture, e.sizes.totalKB = e.sizes.modelKB + e.sizes.textureKB, this.t("缓存统计信息", e), i(e);
      };
    });
  }
}
function $(g, t) {
  return g !== void 0 ? g : t;
}
export {
  b as default
};