import {Composition, staticFile} from 'remotion';
import {Highlight} from './Highlight';

export const FPS = 30;

// The cut and its timing come from pick.py; the video is as long as its audio.
const calculateMetadata = async () => {
  const data = await fetch(staticFile('highlight.json')).then((r) => r.json());
  return {durationInFrames: Math.ceil(data.duration * FPS), props: {data}};
};

export const Root = () => (
  <Composition
    id="Highlight"
    component={Highlight}
    durationInFrames={FPS}
    fps={FPS}
    width={1920}
    height={1080}
    defaultProps={{data: null}}
    calculateMetadata={calculateMetadata}
  />
);
