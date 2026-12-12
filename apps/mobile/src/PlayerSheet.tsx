import { useEffect, useRef, useState } from 'react';
import { ActivityIndicator, Modal, Pressable, ScrollView, StyleSheet, Switch, Text, View } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';
import Slider from '@react-native-community/slider';
import type { usePlayback } from './usePlayback';
import { colors } from './theme';
import { Button, clock, Icon, IconButton, ui } from './ui';
import { trackKey } from '../../../src/lib/native/protocol';
import { SeekInteraction } from './seek-interaction';

export type Playback = ReturnType<typeof usePlayback> & { queueNotice?: string | null };
export function PlayerSheet({ visible, onClose, playback, onRead, onInteraction }: {
  visible: boolean; onClose(): void; playback: Playback; onRead(url: string): void; onInteraction(): void;
}) {
  const [dragging, setDragging] = useState(false);
  const [position, setPosition] = useState(0);
  const { track, status } = playback;
  const key = track ? trackKey(track) : null;
  const seeking = useRef(new SeekInteraction()).current;
  seeking.configure(key, visible);
  useEffect(() => { setDragging(false); setPosition(0); }, [key, visible]);
  if (!track) return null;
  return <Modal visible={visible} animationType="slide" presentationStyle="pageSheet" onRequestClose={onClose}>
    <SafeAreaView style={ui.page}>
      <View style={styles.header}><Text style={ui.eyebrow}>ĐANG NGHE</Text><IconButton icon="chevron-down-outline" label="Thu gọn trình phát" onPress={onClose} /></View>
      <ScrollView contentContainerStyle={[ui.content, styles.content]}>
        <View style={styles.titles}>
          <Text style={ui.eyebrow}>{track.uid.toUpperCase()} · {track.version.kind === 'sutta' ? 'KINH VĂN' : 'DIỄN GIẢI'}</Text>
          <Text accessibilityRole="header" style={ui.title}>{track.title}</Text>
          <Text style={ui.body}>{track.version.label}</Text>
          {track.version.review_status === 'pending' && <Text style={styles.review}>Chờ nghe duyệt</Text>}
        </View>
        <View style={{ gap: 8 }}>
          <Slider key={key} accessibilityLabel="Vị trí phát" minimumValue={0} maximumValue={Math.max(1, status.duration)}
            value={dragging ? position : status.position} disabled={status.loading}
            minimumTrackTintColor={colors.accent} maximumTrackTintColor={colors.line} thumbTintColor={colors.accent}
            onSlidingStart={value => {
              const action = seeking.start(key, value);
              if (action.type !== 'preview') return;
              onInteraction(); setDragging(true); setPosition(action.position);
            }}
            onValueChange={value => {
              const action = seeking.change(key, value);
              if (action.type === 'preview') setPosition(action.position);
              else if (action.type === 'seek') { onInteraction(); playback.seek(action.position); }
            }}
            onSlidingComplete={value => {
              const action = seeking.complete(key, value);
              if (action.type !== 'seek') return;
              playback.seek(action.position); setDragging(false);
            }}
            accessibilityValue={{ text: `${clock(status.position)} trên ${clock(status.duration)}` }} />
          <View style={styles.times}><Text style={ui.small}>{clock(dragging ? position : status.position)}</Text><Text style={ui.small}>{clock(status.duration)}</Text></View>
        </View>
        <View style={styles.transport}>
          <Pressable accessibilityRole="button" accessibilityLabel="Lùi 15 giây" onPress={() => playback.skip(-15)} style={styles.skip}><Icon name="play-back-outline" size={26} /><Text style={ui.small}>15 giây</Text></Pressable>
          <Pressable accessibilityRole="button" accessibilityLabel={status.playing ? 'Tạm dừng' : status.loading ? 'Dừng chờ phát' : 'Phát'}
            onPress={playback.toggle} style={({ pressed }) => [styles.play, pressed && ui.pressed]}>
            {status.loading ? <ActivityIndicator color={colors.onAccent} /> : <Icon name={status.playing ? 'pause' : 'play'} color={colors.onAccent} size={32} />}
          </Pressable>
          <Pressable accessibilityRole="button" accessibilityLabel="Tiến 15 giây" onPress={() => playback.skip(15)} style={styles.skip}><Icon name="play-forward-outline" size={26} /><Text style={ui.small}>15 giây</Text></Pressable>
        </View>
        <View style={styles.autoNextRow}>
          <View style={ui.grow}>
            <Text style={ui.body}>Tự chuyển bài</Text>
            <Text style={ui.small}>{status.queueRemaining
              ? status.autoNext
                ? `Tiếp tục qua ${status.queueRemaining} bài cùng bản nghe.`
                : `Sẽ dừng ở bài này · ${status.queueRemaining} bài đang chờ.`
              : 'Bật để tiếp tục khi phát từ danh sách bài nghe.'}</Text>
          </View>
          <Switch accessibilityRole="switch" accessibilityLabel="Tự chuyển sang bài nghe kế tiếp"
            accessibilityState={{ checked: status.autoNext }} value={status.autoNext}
            onValueChange={playback.setAutoNext} trackColor={{ false: colors.line, true: colors.accentSoft }}
            thumbColor={status.autoNext ? colors.accent : colors.muted} ios_backgroundColor={colors.line} />
        </View>
        {playback.queueNotice && <View style={ui.warning}>
          <Text accessibilityRole="alert" style={ui.warningText}>{playback.queueNotice}</Text>
        </View>}
        <View style={styles.trackNavigation}>
          <Pressable accessibilityRole="button" accessibilityLabel="Bài nghe trước"
            accessibilityState={{ disabled: !status.previousAvailable }} disabled={!status.previousAvailable}
            onPress={playback.previousTrack} style={[styles.trackButton, !status.previousAvailable && styles.trackButtonDisabled]}>
            <Icon name="play-skip-back-outline" color={status.previousAvailable ? colors.accent : colors.muted} size={18} />
            <Text style={[styles.trackButtonText, !status.previousAvailable && styles.trackButtonTextDisabled]}>Bài trước</Text>
          </Pressable>
          <Pressable accessibilityRole="button" accessibilityLabel="Bài nghe kế tiếp"
            accessibilityState={{ disabled: status.queueRemaining === 0 }} disabled={status.queueRemaining === 0}
            onPress={playback.nextTrack} style={[styles.trackButton, status.queueRemaining === 0 && styles.trackButtonDisabled]}>
            <Text style={[styles.trackButtonText, status.queueRemaining === 0 && styles.trackButtonTextDisabled]}>Bài kế tiếp</Text>
            <Icon name="play-skip-forward-outline" color={status.queueRemaining > 0 ? colors.accent : colors.muted} size={18} />
          </Pressable>
        </View>
        {status.error && <View style={ui.warning}><Text accessibilityRole="alert" style={ui.warningText}>{status.error}</Text>
          <Button secondary onPress={playback.retry}>Thử lại</Button>
        </View>}
        <ListeningSaveNotice playback={playback} />
        <View style={styles.rates} accessibilityRole="radiogroup" accessibilityLabel="Tốc độ phát">
          {[0.85, 1, 1.15, 1.25, 1.5].map(rate => <Pressable key={rate} accessibilityRole="radio" accessibilityState={{ checked: rate === status.rate }}
            accessibilityLabel={`Tốc độ ${rate}`} onPress={() => playback.setRate(rate)} style={[styles.rate, rate === status.rate && styles.activeRate]}>
            <Text style={[ui.small, rate === status.rate && { color: colors.accent, fontWeight: '600' }]}>{rate}×</Text>
          </Pressable>)}
        </View>
        {status.preferenceError && <Text accessibilityRole="alert" style={ui.warningText}>{status.preferenceError}</Text>}
        {track.version.kind === 'sutta' && track.version.scripture_start_seconds > 0 && <View style={{ gap: 8 }}>
          <Button secondary onPress={() => playback.seek(0)}>Nghe từ phần tóm tắt</Button>
          <Button secondary onPress={() => playback.seek(track.version.scripture_start_seconds)}>Đến phần kinh văn</Button>
        </View>}
        <Button secondary icon="stop-outline" onPress={() => { playback.stop(); onClose(); }}>Dừng nghe</Button>
        <Text style={ui.body}>{track.version.description}</Text>
        <Button secondary icon="book-outline" onPress={() => { onClose(); onRead(track.pageUrl); }}>Mở bài đọc</Button>
        <Text style={ui.small}>Vị trí nghe được lưu riêng cho bản audio này.</Text>
      </ScrollView>
    </SafeAreaView>
  </Modal>;
}

/** This notice does not depend on the current track: a failed save can belong
 * to a recording that has already been stopped or replaced. */
export function ListeningSaveNotice({ playback }: { playback: Pick<Playback, 'persistence' | 'retrySaves'> }) {
  const { pendingCount, error } = playback.persistence;
  if (!pendingCount) return null;
  return <View style={ui.warning}>
    <Text accessibilityRole="alert" style={ui.warningText}>{error ?? 'Chưa lưu được vị trí nghe trên thiết bị.'}</Text>
    <Text style={ui.small}>{pendingCount} vị trí nghe đang chờ lưu trong phiên này. Hãy thử lưu lại trước khi đóng ứng dụng.</Text>
    <Button secondary onPress={() => { playback.retrySaves(); }}>Thử lưu lại</Button>
  </View>;
}

export function MiniPlayer({ playback, onOpen }: { playback: Playback; onOpen(): void }) {
  const { track, status } = playback;
  if (!track) return null;
  return <View style={styles.mini}>
    <Pressable onPress={onOpen} accessibilityRole="button" accessibilityLabel={`Mở trình phát: ${track.title}`} style={styles.miniInfo}>
      <Icon name="headset-outline" />
      <View style={ui.grow}><Text numberOfLines={1} style={styles.miniTitle}>{track.title}</Text><Text numberOfLines={1} style={ui.small}>{track.version.label} · {clock(status.position)}</Text></View>
    </Pressable>
    <IconButton icon={status.playing ? 'pause' : 'play'} label={status.playing ? 'Tạm dừng audio' : status.loading ? 'Dừng chờ phát' : 'Phát audio'} onPress={playback.toggle} />
  </View>;
}

const styles = StyleSheet.create({
  header: { flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', paddingHorizontal: 24, borderBottomWidth: 1, borderBottomColor: colors.line },
  content: { gap: 20 },
  titles: { gap: 8 },
  review: { color: colors.warning, backgroundColor: colors.warningSoft, fontSize: 13, padding: 8, alignSelf: 'flex-start', borderRadius: 4 },
  times: { flexDirection: 'row', justifyContent: 'space-between' },
  transport: { flexDirection: 'row', alignItems: 'center', justifyContent: 'center', gap: 32 },
  play: { height: 72, width: 72, borderRadius: 36, backgroundColor: colors.accent, alignItems: 'center', justifyContent: 'center' },
  skip: { minWidth: 60, minHeight: 60, alignItems: 'center', justifyContent: 'center', gap: 4 },
  rates: { flexDirection: 'row', flexWrap: 'wrap', justifyContent: 'center', gap: 6 },
  autoNextRow: { minHeight: 56, flexDirection: 'row', alignItems: 'center', gap: 12, padding: 12, backgroundColor: colors.soft, borderRadius: 4 },
  trackNavigation: { flexDirection: 'row', gap: 8 },
  trackButton: { flex: 1, minHeight: 44, flexDirection: 'row', alignItems: 'center', justifyContent: 'center', gap: 8,
    backgroundColor: colors.soft, borderRadius: 4, paddingHorizontal: 8 },
  trackButtonDisabled: { backgroundColor: colors.paper, borderWidth: 1, borderColor: colors.line },
  trackButtonText: { color: colors.accent, fontSize: 13, fontWeight: '600' },
  trackButtonTextDisabled: { color: colors.muted, fontWeight: '400' },
  rate: { minHeight: 44, minWidth: 50, borderRadius: 4, paddingHorizontal: 8, justifyContent: 'center', alignItems: 'center' },
  activeRate: { backgroundColor: colors.accentSoft, borderWidth: 1, borderColor: colors.accent },
  mini: { flexDirection: 'row', alignItems: 'center', backgroundColor: colors.soft, padding: 8, paddingLeft: 16, borderTopWidth: 1, borderTopColor: colors.line },
  miniInfo: { flex: 1, flexDirection: 'row', alignItems: 'center', minHeight: 48, gap: 12 },
  miniTitle: { color: colors.ink, fontSize: 15, fontWeight: '600', lineHeight: 22 },
});
