// One current-size scene and optical-coverage target, allocated only for
// independent eyes. Composite once so overlapping head passes fade together.
export class EyeOpacityLayer {
  constructor(gl) {
    this.gl = gl;
    this.zero = new Float32Array(4);
    const colorSamples = gl.getInternalformatParameter(gl.RENDERBUFFER, gl.RGBA8, gl.SAMPLES);
    const depthSamples = gl.getInternalformatParameter(gl.RENDERBUFFER, gl.DEPTH_COMPONENT16, gl.SAMPLES);
    this.samples = gl.getContextAttributes().antialias
      ? Math.max(0, ...colorSamples.filter(n => n <= 4 && depthSamples.includes(n))) : 0;
  }

  release() {
    const gl = this.gl;
    for (const texture of this.textures || []) gl.deleteTexture(texture);
    for (const buffer of this.colorBuffers || []) gl.deleteRenderbuffer(buffer);
    if (this.depth) gl.deleteRenderbuffer(this.depth);
    if (this.framebuffer) gl.deleteFramebuffer(this.framebuffer);
    if (this.resolveFramebuffer) gl.deleteFramebuffer(this.resolveFramebuffer);
    this.textures = null;
    this.colorBuffers = null;
    this.resolveFramebuffer = null;
    this.depth = this.framebuffer = null;
  }

  begin(width, height, enabled) {
    const gl = this.gl;
    if (!enabled) {
      this.release();
      gl.bindFramebuffer(gl.FRAMEBUFFER, null);
      return;
    }
    if (!this.framebuffer || this.width !== width || this.height !== height) {
      this.release();
      this.width = width; this.height = height;
      this.framebuffer = gl.createFramebuffer();
      if (this.samples) this.resolveFramebuffer = gl.createFramebuffer();
      gl.bindFramebuffer(gl.FRAMEBUFFER, this.resolveFramebuffer || this.framebuffer);
      this.textures = [0, 1].map(index => {
        const texture = gl.createTexture();
        gl.bindTexture(gl.TEXTURE_2D, texture);
        gl.texStorage2D(gl.TEXTURE_2D, 1, gl.RGBA8, width, height);
        gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.NEAREST);
        gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.NEAREST);
        gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0+index, gl.TEXTURE_2D, texture, 0);
        return texture;
      });
      gl.drawBuffers([gl.COLOR_ATTACHMENT0, gl.COLOR_ATTACHMENT1]);
      if (this.samples) {
        if (gl.checkFramebufferStatus(gl.FRAMEBUFFER) !== gl.FRAMEBUFFER_COMPLETE) {
          this.release();
          gl.bindFramebuffer(gl.FRAMEBUFFER, null);
          throw Error("Independent eye opacity resolve target is unavailable.");
        }
        gl.bindFramebuffer(gl.FRAMEBUFFER, this.framebuffer);
        this.colorBuffers = [0, 1].map(index => {
          const buffer = gl.createRenderbuffer();
          gl.bindRenderbuffer(gl.RENDERBUFFER, buffer);
          gl.renderbufferStorageMultisample(gl.RENDERBUFFER, this.samples, gl.RGBA8, width, height);
          gl.framebufferRenderbuffer(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0+index, gl.RENDERBUFFER, buffer);
          return buffer;
        });
      }
      this.depth = gl.createRenderbuffer();
      gl.bindRenderbuffer(gl.RENDERBUFFER, this.depth);
      if (this.samples) {
        gl.renderbufferStorageMultisample(gl.RENDERBUFFER, this.samples, gl.DEPTH_COMPONENT16, width, height);
      } else gl.renderbufferStorage(gl.RENDERBUFFER, gl.DEPTH_COMPONENT16, width, height);
      gl.framebufferRenderbuffer(gl.FRAMEBUFFER, gl.DEPTH_ATTACHMENT, gl.RENDERBUFFER, this.depth);
      gl.drawBuffers([gl.COLOR_ATTACHMENT0, gl.COLOR_ATTACHMENT1]);
      if (gl.checkFramebufferStatus(gl.FRAMEBUFFER) !== gl.FRAMEBUFFER_COMPLETE) {
        this.release();
        gl.bindFramebuffer(gl.FRAMEBUFFER, null);
        throw Error("Independent eye opacity framebuffer is unavailable.");
      }
    }
    gl.bindFramebuffer(gl.FRAMEBUFFER, this.framebuffer);
  }

  finish(opacity) {
    if (!this.framebuffer) return;
    const gl = this.gl;
    if (!this.program) {
      const compile = (type, source) => {
        const shader = gl.createShader(type);
        gl.shaderSource(shader, source);
        gl.compileShader(shader);
        if (!gl.getShaderParameter(shader, gl.COMPILE_STATUS)) {
          const error = gl.getShaderInfoLog(shader);
          gl.deleteShader(shader);
          throw Error(`Eye opacity shader failed: ${error}`);
        }
        return shader;
      };
      const vertex = compile(gl.VERTEX_SHADER, `#version 300 es
        out vec2 uv;
        void main() {
          uv=vec2(float((gl_VertexID<<1)&2),float(gl_VertexID&2));
          gl_Position=vec4(uv*2.0-1.0,0.0,1.0);
        }`);
      const fragment = compile(gl.FRAGMENT_SHADER, `#version 300 es
        precision highp float;
        in vec2 uv;
        uniform sampler2D scene, optical;
        uniform float opacity;
        out vec4 result;
        void main() {
          vec4 face=texture(scene,uv);
          vec4 eye=texture(optical,uv);
          vec4 combined=face*opacity+eye*(1.0-opacity);
          result=vec4(combined.a>0.0 ? combined.rgb/combined.a : vec3(0.0),combined.a);
        }`);
      this.program = gl.createProgram();
      gl.attachShader(this.program, vertex); gl.attachShader(this.program, fragment);
      gl.linkProgram(this.program);
      gl.deleteShader(vertex); gl.deleteShader(fragment);
      if (!gl.getProgramParameter(this.program, gl.LINK_STATUS)) {
        throw Error(`Eye opacity renderer failed: ${gl.getProgramInfoLog(this.program)}`);
      }
      this.vao = gl.createVertexArray();
      this.opacity = gl.getUniformLocation(this.program, "opacity");
      this.samplers = ["scene", "optical"].map(name => gl.getUniformLocation(this.program, name));
    }
    if (this.resolveFramebuffer) {
      gl.bindFramebuffer(gl.READ_FRAMEBUFFER, this.framebuffer);
      gl.bindFramebuffer(gl.DRAW_FRAMEBUFFER, this.resolveFramebuffer);
      for (const index of [0, 1]) {
        gl.readBuffer(gl.COLOR_ATTACHMENT0+index);
        gl.drawBuffers(index ? [gl.NONE, gl.COLOR_ATTACHMENT1] : [gl.COLOR_ATTACHMENT0, gl.NONE]);
        gl.blitFramebuffer(0, 0, this.width, this.height, 0, 0, this.width, this.height,
          gl.COLOR_BUFFER_BIT, gl.NEAREST);
      }
    }
    gl.bindFramebuffer(gl.FRAMEBUFFER, null);
    gl.useProgram(this.program);
    gl.bindVertexArray(this.vao);
    gl.disable(gl.DEPTH_TEST);
    gl.disable(gl.BLEND);
    for (const [index, location] of this.samplers.entries()) {
      gl.activeTexture(gl.TEXTURE0+index);
      gl.bindTexture(gl.TEXTURE_2D, this.textures[index]);
      gl.uniform1i(location, index);
    }
    gl.uniform1f(this.opacity, opacity);
    gl.drawArrays(gl.TRIANGLES, 0, 3);
    gl.bindVertexArray(null);
    gl.activeTexture(gl.TEXTURE1); gl.bindTexture(gl.TEXTURE_2D, null);
    gl.activeTexture(gl.TEXTURE0); gl.bindTexture(gl.TEXTURE_2D, null);
    gl.enable(gl.DEPTH_TEST);
  }
}
