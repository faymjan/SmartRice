import {
  Cartesian2,
  Cartesian3,
  Color,
  Ellipsoid,
  PostProcessStage,
  PostProcessStageComposite,
  PostProcessStageLibrary,
  Viewer
} from "cesium";
import { computed, onBeforeUnmount, ref } from "vue";

// ==================== Types ====================
type WeatherEffectType = "none" | "rain" | "snow" | "fog";
type EffectItemType =
  | "rain"
  | "snow"
  | "fog"
  | "bloom"
  | "brightness"
  | "nightVision"
  | "blackWhite";

interface UseSceneEffectsHookOptions {
  getViewer?: () => Viewer | undefined;
}

// ==================== Shader Constants ====================
const RainGLSL = `
precision highp float;
uniform sampler2D colorTexture;
in vec2 v_textureCoordinates;
out vec4 fragColor;

float hash(float x){
    return fract(sin(x*133.3)*13.13);
}
void main(){
    float time=czm_frameNumber/60.;
    vec2 resolution=czm_viewport.zw;
    vec2 uv=(gl_FragCoord.xy*2.-resolution)/min(resolution.x,resolution.y);
    vec3 c=vec3(.6,.7,.8);
    float a=-.4;
    float si=sin(a),co=cos(a);
    uv*=mat2(co,-si,si,co);
    uv*=length(uv+vec2(0.,4.9))*.3+1.;
    float v=1.-sin(hash(floor(uv.x*100.))*2.);
    float b=clamp(abs(sin(20.*time*v+uv.y*(5./(2.+v))))-.95,0.,1.)*20.;
    c*=v*b;

    fragColor=mix(texture(colorTexture,v_textureCoordinates),vec4(c,1.),.5);
}`;

const SnowGLSL = `
precision highp float;
uniform sampler2D colorTexture;
in vec2 v_textureCoordinates;
out vec4 fragColor;

float snow(vec2 uv,float scale){
    float time=float(czm_frameNumber)/60.;
    float w=smoothstep(1.,0.,-uv.y*(scale/10.));
    if(w<.1)return 0.;
    uv+=time/scale;
    uv.y+=time*2./scale;
    uv.x+=sin(uv.y+time*.5)/scale;
    uv*=scale;
    vec2 s=floor(uv),f=fract(uv),p;
    float k=3.,d;
    p=.5+.35*sin(11.*fract(sin((s+p+scale)*mat2(7,3,6,5))*5.))-f;
    d=length(p);
    k=min(d,k);
    k=smoothstep(0.,k,sin(f.x+f.y)*.01);
    return k*w;
}

void main(){
    vec2 resolution=czm_viewport.zw;
    vec2 uv=(gl_FragCoord.xy*2.-resolution.xy)/min(resolution.x,resolution.y);
    vec3 finalColor=vec3(0.);
    float c=0.;
    c+=snow(uv,30.)*0.;
    c+=snow(uv,20.)*0.;
    c+=snow(uv,15.)*0.;
    c+=snow(uv,10.);
    c+=snow(uv,8.);
    c+=snow(uv,6.);
    c+=snow(uv,5.);
    finalColor=vec3(c);
    finalColor=finalColor*1.2;
    fragColor=mix(texture(colorTexture,v_textureCoordinates),vec4(finalColor,1.),.2);
}`;

const GrayscaleGLSL = `
precision mediump float;
uniform sampler2D colorTexture;
in vec2 v_textureCoordinates;
uniform float scale;
const mediump vec3 factor=vec3(.299,.587,.114);
void main(){
    vec4 textureColor=texture(colorTexture,v_textureCoordinates);
    float grayVal=textureColor.r*factor.r+textureColor.g*factor.g+textureColor.b*factor.b;
    out_FragColor=vec4(vec3(grayVal).rgb*scale,1.);
}`;

const LogarithmicTransformGLSL = `
precision mediump float;
uniform sampler2D colorTexture;
in vec2 v_textureCoordinates;
uniform float scale;
void main(){
    vec4 textureColor=texture(colorTexture,v_textureCoordinates);
    vec3 logColor=log(textureColor.rgb+1.);
    out_FragColor=vec4(logColor.rgb*scale,1.);
}`;

const GammaTransformationGLSL = `
precision mediump float;
uniform sampler2D colorTexture;
in vec2 v_textureCoordinates;
uniform float power;
uniform float factor;
void main(){
    vec4 textureColor=texture(colorTexture,v_textureCoordinates);
    vec3 gammaColor=pow(textureColor.rgb,vec3(power));
    out_FragColor=vec4(gammaColor.rgb*factor,1.);
}`;

const NeighborhoodProcessingStageGLSL = `
precision mediump float;
uniform sampler2D colorTexture;
in vec2 v_textureCoordinates;
uniform float kernel[9];
uniform float kernelWeight;
void main(){
    vec2 onePixel=vec2(1.,1.)/czm_viewport.zw;
    vec4 colorSum=
    texture(colorTexture,v_textureCoordinates+onePixel*vec2(-1.,-1.))*kernel[0]+
    texture(colorTexture,v_textureCoordinates+onePixel*vec2(0.,-1.))*kernel[1]+
    texture(colorTexture,v_textureCoordinates+onePixel*vec2(1.,-1.))*kernel[2]+
    texture(colorTexture,v_textureCoordinates+onePixel*vec2(-1.,0.))*kernel[3]+
    texture(colorTexture,v_textureCoordinates+onePixel*vec2(0.,0.))*kernel[4]+
    texture(colorTexture,v_textureCoordinates+onePixel*vec2(1.,.0))*kernel[5]+
    texture(colorTexture,v_textureCoordinates+onePixel*vec2(-1.,1.))*kernel[6]+
    texture(colorTexture,v_textureCoordinates+onePixel*vec2(.0,1.))*kernel[7]+
    texture(colorTexture,v_textureCoordinates+onePixel*vec2(1.,1.))*kernel[8];
    out_FragColor=vec4((colorSum/kernelWeight).rgb,1.);
}`;

const SceneBrightnessGLSL = `
uniform sampler2D colorTexture;
in vec2 v_textureCoordinates;
uniform float scale;
uniform vec3 offset;
void main(){
    vec4 color=texture(colorTexture,v_textureCoordinates);
    out_FragColor=vec4(color.rgb*scale+offset,1.);
}`;

const ContrastStageGLSL = `
uniform sampler2D colorTexture;
in vec2 v_textureCoordinates;
uniform float contrast;
const mediump vec3 leakColor=vec3(.5);
void main(){
    vec4 textureColor=texture(colorTexture,v_textureCoordinates);
    out_FragColor=vec4((textureColor.rgb-leakColor.rgb)*contrast+leakColor.rgb,1.);
}`;

const MosaicStageGLSL = `
uniform sampler2D colorTexture;
in vec2 v_textureCoordinates;
uniform float factor;
void main(){
    vec2 mosaicSize=vec2(1./factor);
    float mosaicX=floor(v_textureCoordinates.x/mosaicSize.x)*mosaicSize.x;
    float mosaicY=floor(v_textureCoordinates.y/mosaicSize.y)*mosaicSize.y;
    vec2 mosaicST=vec2(mosaicX,mosaicY);
    vec4 color=texture(colorTexture,mosaicST);
    out_FragColor=vec4(color.rgb,1.);
}`;

const WaterMaskStageGLSL = `
uniform sampler2D colorTexture;
in vec2 v_textureCoordinates;
uniform sampler2D waterMask;
uniform vec2 repeat;
uniform float alpha;
void main(){
    vec4 color=texture(colorTexture,v_textureCoordinates);
    vec4 maskTexture=texture(waterMask,fract(repeat*v_textureCoordinates));
    vec3 mixedColor=mix(color.rgb,maskTexture.rgb,alpha);
    out_FragColor=vec4(mixedColor.rgb,1.);
}`;

const HeightFogGLSL = `
uniform sampler2D colorTexture;
uniform sampler2D depthTexture;
in vec2 v_textureCoordinates;
uniform float u_earthRadiusOnCamera;
uniform float u_cameraHeight;
uniform float u_fogHeight;
uniform vec3 u_fogColor;
uniform float u_globalDensity;
vec4 getWorldCoordinate(sampler2D depthTexture,vec2 texCoords){
    float depthOrLogDepth=czm_unpackDepth(texture(depthTexture,texCoords));
    vec4 eyeCoordinate=czm_windowToEyeCoordinates(gl_FragCoord.xy,depthOrLogDepth);
    eyeCoordinate=eyeCoordinate/eyeCoordinate.w;
    vec4 worldCoordinate=czm_inverseView*eyeCoordinate;
    worldCoordinate=worldCoordinate/worldCoordinate.w;
    return worldCoordinate;
}
float getRoughHeight(vec4 worldCoordinate){
    float disToCenter=length(vec3(worldCoordinate));
    return disToCenter-u_earthRadiusOnCamera;
}
float projectVector(vec3 a,vec3 b){
    float scale=dot(a,b)/dot(b,b);
    float k=scale/abs(scale);
    return k*length(scale*b);
}
float linearHeightFog(vec3 positionToCamera,float cameraHeight,float pixelHeight,float fogMaxHeight){
    float globalDensity=u_globalDensity/10.;
    vec3 up=-1.*normalize(czm_viewerPositionWC);
    float vh=projectVector(normalize(positionToCamera),up);
    float s=step(100.,length(positionToCamera));
    vec3 sub=mix(positionToCamera,normalize(positionToCamera)*100.,s);
    positionToCamera-=sub;
    cameraHeight=mix(pixelHeight,cameraHeight-100.*vh,s);
    float b=mix(cameraHeight,fogMaxHeight,step(fogMaxHeight,cameraHeight));
    float a=mix(pixelHeight,fogMaxHeight,step(fogMaxHeight,pixelHeight));
    float fog=(b-a)-.5*(pow(b,2.)-pow(a,2.))/fogMaxHeight;
    fog=globalDensity*fog/vh;
    if(abs(vh)<=.01&&cameraHeight<fogMaxHeight){
        float disToCamera=length(positionToCamera);
        fog=globalDensity*(1.-cameraHeight/fogMaxHeight)*disToCamera;
    }
    fog=mix(0.,1.,fog/(fog+1.));
    return fog;
}
void main(void){
    vec4 color=texture(colorTexture,v_textureCoordinates);
    vec4 positionWC=getWorldCoordinate(depthTexture,v_textureCoordinates);
    float pixelHeight=getRoughHeight(positionWC);
    vec3 positionToCamera=vec3(vec3(positionWC)-czm_viewerPositionWC);
    float fog=linearHeightFog(positionToCamera,u_cameraHeight,pixelHeight,u_fogHeight);
    out_FragColor=mix(color,vec4(u_fogColor,1.),fog);
}`;

const AtmosphericScatteringGLSL = `
precision highp float;
uniform float earthRadius;
uniform float bDensity;
uniform vec4 bColor;
const float PI=3.14159265359;
const float TWO_PI=6.28318530718;
const float FOUR_PI=12.5663706144;
#define PRIMARY_STEPS 16
#define LIGHT_STEPS 4
vec2 raySphereIntersect(vec3 r0,vec3 rd,float sr){
    float a=dot(rd,rd);
    float b=2.*dot(rd,r0);
    float c=dot(r0,r0)-(sr*sr);
    float d=(b*b)-4.*a*c;
    if(d<0.)return vec2(-1.,-1.);
    float squaredD=sqrt(d);
    return vec2(( -b-squaredD)/(2.*a),(-b+squaredD)/(2.*a));
}
float saturate(float value){ return clamp(value,0.,1.); }
vec3 light_intensity=vec3(100.);
vec3 beta_ray=vec3(5.5e-6,13.e-6,22.4e-6);
vec3 beta_mie=vec3(21e-6);
vec3 beta_ambient=vec3(0.);
float g=.9;
float height_ray=10e3;
float height_mie=3.2e3;
float density_multiplier=4.;
vec4 calculate_scattering(vec3 start,vec3 dir,float maxDistance,vec3 light_dir){
    float a=dot(dir,dir);
    float b=2.*dot(dir,start);
    float atmoRadiusSquared=pow((earthRadius+101000.),2.);
    float planetRadius=earthRadius-10000.;
    float c=dot(start,start)-atmoRadiusSquared;
    float d=(b*b)-4.*a*c;
    if(d<0.)return vec4(0.);
    float squaredD=sqrt(d);
    vec2 ray_length=vec2(max((-b-squaredD)/(2.*a),0.),min((-b+squaredD)/(2.*a),maxDistance));
    if(ray_length.x>ray_length.y)return vec4(0.);
    bool allow_mie=maxDistance>ray_length.y;
    float step_size_i=(ray_length.y-ray_length.x)/float(PRIMARY_STEPS);
    float ray_pos_i=ray_length.x;
    vec3 total_ray=vec3(0.);
    vec3 total_mie=vec3(0.);
    vec2 opt_i=vec2(0.);
    vec2 scale_height=vec2(height_ray,height_mie);
    float mu=dot(dir,light_dir);
    float mumu=mu*mu;
    float gg=g*g;
    float phase_ray=3./(50.2654824574)*(1.+mumu);
    float phase_mie=(allow_mie?3.:.5)/(25.1327412287)*((1.-gg)*(mumu+1.))/(pow(1.+gg-2.*mu*g,1.5)*(2.+gg));
    for(int i=0;i<PRIMARY_STEPS;++i){
        vec3 pos_i=start+dir*(ray_pos_i+step_size_i);
        float height_i=length(pos_i)-planetRadius;
        vec2 density=exp(-height_i/scale_height)*step_size_i;
        opt_i+=density;
        a=dot(light_dir,light_dir);
        b=2.*dot(light_dir,pos_i);
        c=dot(pos_i,pos_i)-atmoRadiusSquared;
        d=(b*b)-4.*a*c;
        if(d<=0.)d=1.;
        float step_size_l=(-b+sqrt(d))/(2.*a*float(LIGHT_STEPS));
        float ray_pos_l=0.;
        vec2 opt_l=vec2(0.);
        for(int l=0;l<LIGHT_STEPS;++l){
            vec3 pos_l=pos_i+light_dir*(ray_pos_l+step_size_l*.5);
            float height_l=length(pos_l)-planetRadius;
            opt_l+=exp(-height_l/scale_height)*step_size_l;
            ray_pos_l+=step_size_l;
        }
        vec3 attn=exp(-((beta_mie*(opt_i.y+opt_l.y))+(beta_ray*(opt_i.x+opt_l.x))));
        total_ray+=density.x*attn;
        total_mie+=density.y*attn;
        ray_pos_i+=step_size_i;
    }
    float opacity=length(exp(-((beta_mie*opt_i.y)+(beta_ray*opt_i.x))*density_multiplier));
    return vec4((phase_ray*beta_ray*total_ray+phase_mie*beta_mie*total_mie+opt_i.x*beta_ambient)*light_intensity,1.-opacity);
}
uniform sampler2D colorTexture;
uniform sampler2D depthTexture;
in vec2 v_textureCoordinates;
void main(){
    vec4 color=texture(colorTexture,v_textureCoordinates);
    vec4 rawDepthColor=texture(depthTexture,v_textureCoordinates);
    float depth=rawDepthColor.r;
    vec4 positionEC=czm_windowToEyeCoordinates(gl_FragCoord.xy,depth);
    vec4 worldCoordinate=czm_inverseView*positionEC;
    vec3 vWorldPosition=worldCoordinate.xyz/worldCoordinate.w;
    vec3 posToEye=vWorldPosition-czm_viewerPositionWC;
    vec3 direction=normalize(posToEye);
    vec3 lightDirection=normalize(czm_sunPositionWC);
    float distance=length(posToEye);
    if(depth>=1.){ distance=max(distance,10000000.); }
    vec4 atmosphereColor=calculate_scattering(czm_viewerPositionWC,direction,distance,lightDirection);
    color=atmosphereColor+color*(1.-atmosphereColor.a);
    float exposure=1.2;
    color=vec4(1.-exp(-exposure*color));
    float backFogDensity = 0.0;
    backFogDensity+=bDensity*depth;
    color=mix(color,vec4(bColor.rgb,1.),clamp(backFogDensity,0.,1.));
    out_FragColor=color;
}`;

const SkylineSourceGLSL = `
uniform sampler2D colorTexture;
uniform sampler2D depthTexture;
in vec2 v_textureCoordinates;
void main(void){
    float depth=czm_unpackDepth(texture(depthTexture,v_textureCoordinates));
    if(depth<1.-.000001){
        out_FragColor=texture(colorTexture,v_textureCoordinates);
    } else {
        out_FragColor=vec4(1.,0.,0.,1.);
    }
}`;

const SkylineIntoGLSL = `
uniform sampler2D colorTexture;
uniform sampler2D redTexture;
uniform sampler2D silhouetteTexture;
uniform vec4 skyLineColor;
in vec2 v_textureCoordinates;
uniform float lineWidth;
void main(void){
    vec4 redcolor=texture(redTexture,v_textureCoordinates);
    vec4 silhouetteColor=texture(silhouetteTexture,v_textureCoordinates);
    vec4 color=texture(colorTexture,v_textureCoordinates);
    if(redcolor.r==1.){
        out_FragColor=mix(color,skyLineColor.rgba,silhouetteColor.a);
    } else {
        out_FragColor=color;
    }
}`;

// ==================== Texture Utilities ====================
const generateRandomWatermark = () => {
  const characters = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789";
  const randomTextLength = Math.floor(Math.random() * 5) + 5;
  let randomText = "";
  for (let i = 0; i < randomTextLength; i++) {
    randomText += characters.charAt(Math.floor(Math.random() * characters.length));
  }
  return randomText;
};

export const generateRandomWaterMaskTexture = (width = 300, height = 300) => {
  const canvas = document.createElement("canvas");
  const ctx = canvas.getContext("2d");
  if (!ctx) return canvas;
  const watermarkText = generateRandomWatermark();
  const textColor = "rgba(255, 255, 255, 0.3)";
  const fontSize = Math.floor(Math.random() * 20) + 20;
  canvas.width = width;
  canvas.height = height;
  ctx.clearRect(0, 0, canvas.width, canvas.height);
  ctx.font = `${fontSize}px Arial`;
  ctx.fillStyle = textColor;
  ctx.textAlign = "center";
  ctx.textBaseline = "middle";
  const xPos = canvas.width * 0.5;
  const yPos = canvas.height * 0.5;
  ctx.save();
  ctx.translate(xPos, yPos);
  ctx.rotate(Math.PI / 4);
  ctx.fillText(watermarkText, 0, 0);
  ctx.restore();
  return canvas;
};

// ==================== PostProcess Stage Factories ====================
// --- Weather ---
export function createRainStage(options?: Record<string, unknown>) {
  void options;
  return new PostProcessStage({ name: "rain", fragmentShader: RainGLSL, uniforms: {} });
}

export function createSnowStage(options?: Record<string, unknown>) {
  void options;
  return new PostProcessStage({ name: "snow", fragmentShader: SnowGLSL, uniforms: {} });
}

export function createHeightFogState(viewer: Viewer, options?: { fogHeight?: number; fogColor?: Color; fogDensity?: number }) {
  const opts = {
    fogHeight: options?.fogHeight ?? 5000.0,
    fogColor: options?.fogColor ?? new Color(0.82, 0.86, 0.9),
    fogDensity: options?.fogDensity ?? 0.12
  };
  return new PostProcessStage({
    fragmentShader: HeightFogGLSL,
    uniforms: {
      u_earthRadiusOnCamera: () => Cartesian3.magnitude(viewer.camera.positionWC) - viewer.camera.positionCartographic.height,
      u_cameraHeight: () => viewer.camera.positionCartographic.height,
      u_fogColor: () => opts.fogColor,
      u_fogHeight: () => opts.fogHeight,
      // Dynamically attenuate fog density at high altitudes to keep distant scene visible.
      u_globalDensity: () => {
        const h = Math.max(viewer.camera.positionCartographic.height, 0.0);
        const attenuation = Math.max(0.12, Math.min(1.0, opts.fogHeight / (h + opts.fogHeight)));
        return opts.fogDensity * attenuation;
      }
    }
  });
}

// --- Post (panel order: bloom -> brightness -> nightVision -> blackWhite) ---
export function createBrightnessStage(brightness?: number) {
  const stage = PostProcessStageLibrary.createBrightnessStage() as any;
  stage.brightness = brightness || 0.5;
  return stage;
}

export function createNightVisionStage() {
  return PostProcessStageLibrary.createNightVisionStage();
}

export function createBlackAndWhiteStage(gradations?: number) {
  const stage = PostProcessStageLibrary.createBlackAndWhiteStage() as any;
  stage.gradations = gradations;
  return stage;
}

// --- Extended post-process / advanced effects ---
export function createGrayscaleStage(options?: { scale?: number }) {
  const opts = options ?? {};
  const scale = opts.scale || 1.0;
  return new PostProcessStage({
    name: "grayscaleTransformation",
    fragmentShader: GrayscaleGLSL,
    uniforms: { scale }
  });
}

export function createLogarithmicTransformStage(options?: { scale?: number }) {
  const opts = options ?? {};
  const scale = opts.scale || 1.0;
  return new PostProcessStage({ name: "logarithmicTransformStage", fragmentShader: LogarithmicTransformGLSL, uniforms: { scale } });
}

export function createGammaTransformationStage(options?: { factor?: number; power?: number }) {
  const opts = options ?? {};
  const factor = opts.factor || 1.0;
  const power = opts.power || 1.0;
  return new PostProcessStage({ name: "GammaTransformationGLSLStage", fragmentShader: GammaTransformationGLSL, uniforms: { factor, power } });
}

export function createNeighborhoodProcessingStage(options?: { kernel?: number[]; kernelWeight?: number }) {
  const opts = options ?? {};
  const kernel = opts.kernel || [1, 1, 1, 1, 1, 1, 1, 1, 1];
  const kernelWeight = opts.kernelWeight || 9.0;
  return new PostProcessStage({ name: "NeighborhoodProcessingStage", fragmentShader: NeighborhoodProcessingStageGLSL, uniforms: { kernel, kernelWeight } });
}

export function createSceneBrightnessStage(scale?: number, offset?: Cartesian3) {
  const finalScale = scale || 1.0;
  const finalOffset = offset || Cartesian3.ZERO;
  return new PostProcessStage({
    name: "SceneBrightnessStage",
    fragmentShader: SceneBrightnessGLSL,
    uniforms: {
      scale: finalScale,
      offset: () => finalOffset
    }
  });
}

export function createContrastStage(options?: { contrast?: number }) {
  const opts = options ?? {};
  const contrast = opts.contrast || 1.0;
  return new PostProcessStage({ name: "contrastStage", fragmentShader: ContrastStageGLSL, uniforms: { contrast } });
}

export function createSaturationStage(options?: { saturation?: number }) {
  const opts = options ?? {};
  const saturation = opts.saturation || 1.0;
  return new PostProcessStage({
    name: "saturationStage",
    fragmentShader: `
      const mediump vec3 luminanceWeighting = vec3(0.2125, 0.7154, 0.0721);
      uniform sampler2D colorTexture;
      in vec2 v_textureCoordinates;
      uniform float saturation;
      void main() {
        vec4 textureColor = texture(colorTexture, v_textureCoordinates);
        vec3 greyScaleColor = vec3(dot(textureColor.rgb, luminanceWeighting));
        vec3 mixedColor = mix(greyScaleColor, textureColor.rgb, saturation);
        out_FragColor = vec4(mixedColor.rgb , 1.0);
      }`,
    uniforms: { saturation }
  });
}

export function createQualityAdjustmentStage(options: {
  brightness?: number;
  offset?: Cartesian3;
  contrast?: number;
  saturation?: number;
}) {
  const brightnessStage = createSceneBrightnessStage(
    options?.brightness || 1.0,
    options?.offset || Cartesian3.ZERO
  );
  const contrastStage = createContrastStage({ contrast: options?.contrast || 1.0 });
  const saturationStage = createSaturationStage({ saturation: options?.saturation || 1.0 });
  const uniforms = {};
  Object.defineProperties(uniforms, {
    brightness: {
      get() { return brightnessStage.uniforms.scale; },
      set(value) { brightnessStage.uniforms.scale = value; }
    },
    offset: {
      get() { return brightnessStage.uniforms.offset; },
      set(value) { brightnessStage.uniforms.offset = value; }
    },
    contrast: {
      get() { return contrastStage.uniforms.contrast; },
      set(value) { contrastStage.uniforms.contrast = value; }
    },
    saturation: {
      get() { return saturationStage.uniforms.saturation; },
      set(value) { saturationStage.uniforms.saturation = value; }
    }
  });
  return new PostProcessStageComposite({
    inputPreviousStageTexture: true,
    stages: [brightnessStage, contrastStage, saturationStage],
    uniforms
  });
}

export function createMosaicStage(options?: { factor?: number }) {
  const opts = options ?? {};
  const factor = opts.factor || 200.0;
  return new PostProcessStage({ name: "sceneBrightnessStage", fragmentShader: MosaicStageGLSL, uniforms: { factor } });
}

export function createWaterMaskStage(options?: { alpha?: number; repeat?: Cartesian2; waterMask?: string | HTMLCanvasElement | ImageBitmap }) {
  const opts = options ?? {};
  const alpha = opts.alpha || 0.5;
  const repeat = opts.repeat || Cartesian2.ONE;
  const waterMask = opts.waterMask || generateRandomWaterMaskTexture();
  return new PostProcessStage({ name: "waterMaskStage", fragmentShader: WaterMaskStageGLSL, uniforms: { waterMask, alpha, repeat } });
}

export function createGaussianBlurStage(delta?: number, sigma?: number, stepSize?: number) {
  const stage = PostProcessStageLibrary.createBlurStage() as any;
  stage.delta = delta || 1.0;
  stage.sigma = sigma || 2.0;
  stage.stepSize = stepSize || 1.0;
  return stage;
}
export function createDepthOfFieldStage(focalDistance?: number, delta?: number, sigma?: number, stepSize?: number) {
  const stage = PostProcessStageLibrary.createDepthOfFieldStage() as any;
  stage.focalDistance = focalDistance || 87;
  stage.delta = delta || 1.0;
  stage.sigma = sigma || 3.78;
  stage.stepSize = stepSize || 2.5;
  return stage;
}
export function createLensFlareStage(
  intensity?: number,
  distortion?: number,
  ghostDispersal?: number,
  haloWidth?: number,
  dirtAmount?: number,
  earthRadius?: number,
  dirtTexture?: string | ImageBitmap | HTMLCanvasElement,
  starTexture?: string | ImageBitmap | HTMLCanvasElement
) {
  const lensFlare = PostProcessStageLibrary.createLensFlareStage() as any;
  lensFlare.uniforms.intensity = intensity || 2.0;
  lensFlare.uniforms.distortion = distortion || 10.0;
  lensFlare.uniforms.ghostDispersal = ghostDispersal || 0.4;
  lensFlare.uniforms.haloWidth = haloWidth || 0.4;
  lensFlare.uniforms.dirtAmount = dirtAmount || 0.4;
  lensFlare.uniforms.earthRadius = earthRadius || Ellipsoid.WGS84.maximumRadius;
  lensFlare.uniforms.dirtTexture = dirtTexture;
  lensFlare.uniforms.starTexture = starTexture;
  return lensFlare;
}

function createEdgeDetectionStage(color?: Color, length?: number, selected: any[] = []) {
  const stage = PostProcessStageLibrary.createEdgeDetectionStage();
  stage.uniforms.color = color || Color.clone(Color.BLACK);
  stage.uniforms.length = length || 0.25;
  stage.selected = selected;
  return stage;
}

export function createSilhouetteStage(configList: Array<{ name: string; color?: Color; length?: number; selected?: any[] }>) {
  if (!Array.isArray(configList) || configList.length === 0) {
    return null;
  }
  const edgeList: PostProcessStage[] = [];
  const edgeObj: Record<string, PostProcessStage> = {};
  for (let i = 0; i < configList.length; i++) {
    const configItem = configList[i];
    const edge = createEdgeDetectionStage(configItem.color, configItem.length, configItem.selected);
    edgeList.push(edge);
    edgeObj[configItem.name] = edge;
  }
  return {
    stage: PostProcessStageLibrary.createSilhouetteStage(edgeList),
    edges: edgeObj
  };
}

export function createAtmosphericScatteringStage(viewer: Viewer, options?: { density?: number; color?: string }) {
  const opts = options ?? {};
  const camera = viewer.camera;
  return new PostProcessStage({
    fragmentShader: AtmosphericScatteringGLSL,
    uniforms: {
      bDensity: opts.density || 0.01,
      bColor: () => Color.fromCssColorString(opts.color || "#b6d3f5ff"),
      earthRadius: () => Cartesian3.magnitude(camera.positionWC) - camera.positionCartographic.height
    }
  });
}

export function createSkyLineStage(options?: { skyLineColor?: string }) {
  const edgeDetection = PostProcessStageLibrary.createEdgeDetectionStage();
  edgeDetection.uniforms.color = Color.BLACK;
  const skylineSource = new PostProcessStage({ name: "skyline-source-fs", fragmentShader: SkylineSourceGLSL });
  const skylineInto = new PostProcessStage({
    name: "skyline-into",
    fragmentShader: SkylineIntoGLSL,
    uniforms: {
      redTexture: skylineSource.name,
      silhouetteTexture: edgeDetection.name,
      skyLineColor: Color.fromCssColorString(options?.skyLineColor || "#ff0000")
    }
  });
  return new PostProcessStageComposite({
    name: "skyline-composite",
    stages: [edgeDetection, skylineSource, skylineInto],
    inputPreviousStageTexture: false,
    uniforms: edgeDetection.uniforms
  });
}

// ==================== Hook State & Actions ====================
export const useSceneEffectsHook = (options: UseSceneEffectsHookOptions) => {
  const activeWeather = ref<WeatherEffectType>("none");
  const postEffects = ref({
    bloom: false,
    brightness: false,
    nightVision: false,
    blackWhite: false
  });

  const weatherStages = {
    rain: null as PostProcessStage | null,
    snow: null as PostProcessStage | null,
    fog: null as PostProcessStage | null
  };
  const customStages = {
    brightness: null as PostProcessStage | null,
    blackWhite: null as PostProcessStage | null,
    nightVision: null as PostProcessStage | null
  };

  const effects = computed(() => [
    { id: "rain", label: "开启下雨", iconClass: "fas fa-cloud-rain", group: "weather", active: activeWeather.value === "rain" },
    { id: "snow", label: "开启下雪", iconClass: "fas fa-snowflake", group: "weather", active: activeWeather.value === "snow" },
    { id: "fog", label: "开启雾天气", iconClass: "fas fa-smog", group: "weather", active: activeWeather.value === "fog" },
    { id: "bloom", label: "开启泛光", iconClass: "fas fa-bullseye", group: "post", active: postEffects.value.bloom },
    { id: "brightness", label: "开启亮度", iconClass: "fas fa-sun", group: "post", active: postEffects.value.brightness },
    { id: "nightVision", label: "开启夜视", iconClass: "fas fa-gauge-high", group: "post", active: postEffects.value.nightVision },
    { id: "blackWhite", label: "开启黑白", iconClass: "fas fa-star-half-stroke", group: "post", active: postEffects.value.blackWhite }
  ] as Array<{ id: EffectItemType; label: string; iconClass: string; group: string; active: boolean }>);

  const getViewer = () => options.getViewer?.();

  const ensureWeatherStage = (type: "rain" | "snow" | "fog") => {
    const viewer = getViewer();
    if (!viewer) return null;
    if (weatherStages[type]) return weatherStages[type];
    const stage =
      type === "rain"
        ? createRainStage()
        : type === "snow"
          ? createSnowStage()
          : createHeightFogState(viewer, {
              fogHeight: 5000.0,
              fogDensity: 0.12,
              fogColor: new Color(0.82, 0.86, 0.9)
            });
    viewer.scene.postProcessStages.add(stage);
    weatherStages[type] = stage;
    return stage;
  };

  const closeAllWeather = () => {
    const viewer = getViewer();
    if (!viewer) return;
    (["rain", "snow", "fog"] as const).forEach((type) => {
      const stage = weatherStages[type];
      if (stage) {
        stage.enabled = false;
      }
    });
    activeWeather.value = "none";
  };

  const toggleWeather = (target: "rain" | "snow" | "fog") => {
    const viewer = getViewer();
    if (!viewer) return;
    if (activeWeather.value === target) {
      closeAllWeather();
      return;
    }
    closeAllWeather();
    const stage = ensureWeatherStage(target);
    if (stage) {
      stage.enabled = true;
      activeWeather.value = target;
    }
  };

  const ensureBrightnessStage = () => {
    const viewer = getViewer();
    if (!viewer) return null;
    if (customStages.brightness) return customStages.brightness;
    const stage = createBrightnessStage(0.35);
    viewer.scene.postProcessStages.add(stage);
    customStages.brightness = stage;
    return stage;
  };

  const ensureBlackWhiteStage = () => {
    const viewer = getViewer();
    if (!viewer) return null;
    if (customStages.blackWhite) return customStages.blackWhite;
    const stage = createBlackAndWhiteStage(5.0);
    viewer.scene.postProcessStages.add(stage);
    customStages.blackWhite = stage;
    return stage;
  };

  const ensureNightVisionStage = () => {
    const viewer = getViewer();
    if (!viewer) return null;
    if (customStages.nightVision) return customStages.nightVision;
    const stage = createNightVisionStage();
    viewer.scene.postProcessStages.add(stage);
    customStages.nightVision = stage;
    return stage;
  };

  const toggleBloom = () => {
    const viewer = getViewer();
    if (!viewer) return;
    const bloomStage = (viewer.scene.postProcessStages as any)?.bloom;
    if (!bloomStage) {
      postEffects.value.bloom = false;
      return;
    }
    const next = !postEffects.value.bloom;
    postEffects.value.bloom = next;
    bloomStage.enabled = next;
  };

  const toggleBrightness = () => {
    const stage = ensureBrightnessStage();
    if (!stage) return;
    const next = !postEffects.value.brightness;
    postEffects.value.brightness = next;
    stage.enabled = next;
  };

  const toggleNightVision = () => {
    const nightVisionStage = ensureNightVisionStage();
    if (!nightVisionStage) return;
    const next = !postEffects.value.nightVision;
    postEffects.value.nightVision = next;
    nightVisionStage.enabled = next;
  };

  const toggleBlackWhite = () => {
    const stage = ensureBlackWhiteStage();
    if (!stage) return;
    const next = !postEffects.value.blackWhite;
    postEffects.value.blackWhite = next;
    stage.enabled = next;
  };

  const handleToggle = (id: EffectItemType) => {
    if (id === "rain" || id === "snow" || id === "fog") {
      toggleWeather(id);
      return;
    }
    if (id === "bloom") return toggleBloom();
    if (id === "brightness") return toggleBrightness();
    if (id === "nightVision") return toggleNightVision();
    if (id === "blackWhite") return toggleBlackWhite();
  };

  onBeforeUnmount(() => {
    closeAllWeather();
    const viewer = getViewer();
    if (!viewer) return;
    if (weatherStages.rain) viewer.scene.postProcessStages.remove(weatherStages.rain);
    if (weatherStages.snow) viewer.scene.postProcessStages.remove(weatherStages.snow);
    if (weatherStages.fog) viewer.scene.postProcessStages.remove(weatherStages.fog);
    if (customStages.brightness) viewer.scene.postProcessStages.remove(customStages.brightness);
    if (customStages.blackWhite) viewer.scene.postProcessStages.remove(customStages.blackWhite);
    if (customStages.nightVision) viewer.scene.postProcessStages.remove(customStages.nightVision);
    weatherStages.rain = null;
    weatherStages.snow = null;
    weatherStages.fog = null;
    customStages.brightness = null;
    customStages.blackWhite = null;
    customStages.nightVision = null;
    const bloomStage = (viewer.scene.postProcessStages as any)?.bloom;
    if (bloomStage) {
      bloomStage.enabled = false;
    }
    postEffects.value = {
      bloom: false,
      brightness: false,
      nightVision: false,
      blackWhite: false
    };
  });

  return {
    effects,
    handleToggle
  };
};

