import {Config} from '@remotion/cli/config';

Config.setVideoImageFormat('jpeg');
Config.setOverwriteOutput(true);
Config.setPixelFormat('yuv420p');
Config.setCodec('h264');
Config.setCrf(20);
// Software WebGL fallback works reliably on headless Kaggle/Linux CPU runners.
// Override with --gl=angle on desktop GPUs for faster rendering.
Config.setChromiumOpenGlRenderer('swangle');
