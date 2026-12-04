const {getDefaultConfig, mergeConfig} = require('@react-native/metro-config');
const config = {
  resolver: {
    sourceExts: ['js', 'jsx', 'ts', 'tsx', 'cjs', 'json'],
    unstable_enablePackageExports: false,
  },
};
module.exports = mergeConfig(getDefaultConfig(__dirname), config);
