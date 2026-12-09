import { forwardRef, useCallback, useEffect, useImperativeHandle, useRef, useState } from 'react';
import {
  ActivityIndicator, FlatList, Modal, Pressable, StyleSheet, Text, TextInput, View,
  type NativeScrollEvent, type NativeSyntheticEvent,
} from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';
import type { CanonLayerId, CanonSegment, CollectionCode } from '../../../src/lib/canon/types';
import type { NativeTrack, PageInfo, ReadingPosition } from '../../../src/lib/native/protocol';
import type { OfflineAudioTrack, OfflineCatalogItem, OfflineTextDocument } from './offline-database-core';
import type { OfflineDatabaseState, OfflineTextDatabase } from './offline-text-database';
import { colors } from './theme';
import { Button, clock, EmptyState, Icon, ProgressBar, ui } from './ui';

export interface NativeReaderHandle {
  capture(): Promise<boolean>;
  goBack(): void;
  navigate(url: string, position?: ReadingPosition): Promise<boolean>;
  reload(): void;
  suspend(): void;
}

interface NativeReaderProps {
  active: boolean;
  database: OfflineDatabaseState;
  siteUrl: string;
  getReading(url: string): ReadingPosition | null;
  onPage(page: PageInfo): void;
  onReading(position: ReadingPosition): boolean;
  onNavigation(back: boolean): void;
  onAudio(track: NativeTrack): void;
  onError(message: string): void;
}

const collections = [
  { code: 'mn', label: 'Trung Bộ', short: 'MN' },
  { code: 'dn', label: 'Trường Bộ', short: 'DN' },
  { code: 'sn', label: 'Tương Ưng', short: 'SN' },
  { code: 'an', label: 'Tăng Chi', short: 'AN' },
  { code: 'kn', label: 'Tiểu Bộ', short: 'KN' },
] as const satisfies ReadonlyArray<{ code: CollectionCode; label: string; short: string }>;

const columns: ReadonlyArray<{ id: CanonLayerId; label: string }> = [
  { id: 'vi', label: 'Việt 2026' },
  { id: 'pali', label: 'Pāli' },
  { id: 'english', label: 'English' },
  { id: 'viCurrent', label: 'Việt hiện hành' },
];
const statusLabel: Record<string, string> = { draft: 'Bản nháp', review: 'Đang soát', published: 'Đã xuất bản' };
const pageUrl = (siteUrl: string, collection: CollectionCode, uid: string) =>
  new URL(`sutta/${collection}/${uid}/`, siteUrl).href;

function routeFromUrl(url: string, siteUrl: string): { collection: CollectionCode; uid: string } | null {
  try {
    const page = new URL(url);
    const site = new URL(siteUrl);
    const basePath = site.pathname.replace(/\/+$/, '');
    if (page.origin !== site.origin || (basePath && page.pathname !== basePath && !page.pathname.startsWith(`${basePath}/`))) return null;
    const pathname = basePath ? page.pathname.slice(basePath.length) : page.pathname;
    const match = pathname.match(/^\/sutta\/(dn|mn|sn|an|kn)\/([a-z][a-z0-9.-]*)\/?$/);
    return match ? { collection: match[1] as CollectionCode, uid: match[2] } : null;
  } catch { return null; }
}

function absenceText(layer: CanonLayerId, segment: CanonSegment): string {
  if (layer === 'pali') return 'Pāli không có trong bản này.';
  if (layer === 'english') return segment.absence.en === 'not-published-upstream'
    ? 'Bản chụp không có bản Anh cho bài này.' : 'Bản tham khảo để trống ở đoạn này.';
  if (layer === 'viCurrent') return segment.absence.viCurrent === 'not-published-upstream'
    ? 'Bản chụp không có bản Việt hiện hành cho bài này.' : 'Bản Việt hiện hành để trống ở đoạn này.';
  return 'Chưa dịch.';
}

export const NativeReaderScreen = forwardRef<NativeReaderHandle, NativeReaderProps>(function NativeReaderScreen(props, ref) {
  const [selectedCollection, setSelectedCollection] = useState<CollectionCode>('mn');
  const [query, setQuery] = useState('');
  const [catalog, setCatalog] = useState<OfflineCatalogItem[]>([]);
  const [searching, setSearching] = useState(false);
  const [document, setDocument] = useState<OfflineTextDocument | null>(null);
  const [documentLoading, setDocumentLoading] = useState(false);
  const [summaryExpanded, setSummaryExpanded] = useState(false);
  const [layer, setLayer] = useState<CanonLayerId>('vi');
  const [textSize, setTextSize] = useState(1);
  const [audioVersions, setAudioVersions] = useState<OfflineAudioTrack['versions']>([]);
  const [audioSheetVisible, setAudioSheetVisible] = useState(false);
  const [audioLoading, setAudioLoading] = useState(false);
  const [viewError, setViewError] = useState<string | null>(null);
  const [readerKey, setReaderKey] = useState(0);
  const list = useRef<FlatList<CanonSegment>>(null);
  const currentDoc = useRef<OfflineTextDocument | null>(null);
  const currentLayer = useRef<CanonLayerId>('vi');
  const currentSize = useRef(1);
  const visibleSegment = useRef<string | null>(null);
  const scrollMetrics = useRef({ offset: 0, content: 1, viewport: 1 });
  const saveTimer = useRef<ReturnType<typeof setTimeout> | null>(null);
  const lastSaved = useRef('');
  const navigationRequest = useRef(0);
  const scheduleSaveRef = useRef<() => void>(() => {});
  const data = props.database.status === 'ready' ? props.database.database : null;

  currentDoc.current = document;
  currentLayer.current = layer;
  currentSize.current = textSize;

  const saveVisiblePosition = useCallback(() => {
    const activeDoc = currentDoc.current;
    if (!activeDoc) return true;
    const ratio = Math.max(0, Math.min(1,
      scrollMetrics.current.offset / Math.max(1, scrollMetrics.current.content - scrollMetrics.current.viewport)));
    const segmentId = visibleSegment.current;
    const position: ReadingPosition = {
      pageUrl: pageUrl(props.siteUrl, activeDoc.collection, activeDoc.uid),
      title: activeDoc.viTitle,
      uid: activeDoc.uid,
      segmentId,
      segmentOffset: 0,
      scrollRatio: ratio,
      mode: 'vi',
      column: currentLayer.current,
      textSize: currentSize.current,
    };
    const signature = JSON.stringify(position);
    if (signature === lastSaved.current) return true;
    lastSaved.current = signature;
    return props.onReading(position);
  }, [props.onReading, props.siteUrl]);

  const scheduleSave = useCallback(() => {
    if (saveTimer.current) clearTimeout(saveTimer.current);
    saveTimer.current = setTimeout(() => {
      saveTimer.current = null;
      saveVisiblePosition();
    }, 650);
  }, [saveVisiblePosition]);

  const openDocument = useCallback(async (
    collection: CollectionCode, uid: string, requestedPosition?: ReadingPosition,
  ) => {
    if (!data) return false;
    const request = ++navigationRequest.current;
    setDocumentLoading(true);
    setViewError(null);
    try {
      const loaded = await data.getDocument(collection, uid);
      if (request !== navigationRequest.current) return false;
      const canonicalUrl = pageUrl(props.siteUrl, collection, uid);
      let saved = requestedPosition ?? null;
      try { saved ??= props.getReading(canonicalUrl); }
      catch (error) { props.onError(error instanceof Error ? error.message : 'Không đọc được vị trí đã lưu.'); }
      const preferredLayer = columns.some(item => item.id === saved?.column && !loaded.offlineExcludedLayers?.[item.id])
        ? saved!.column as CanonLayerId : 'vi';
      const preferredSize = Math.max(0, Math.min(4, saved?.textSize ?? 1));
      visibleSegment.current = saved?.segmentId ?? loaded.segments[0]?.id ?? null;
      lastSaved.current = '';
      currentDoc.current = loaded;
      currentLayer.current = preferredLayer;
      currentSize.current = preferredSize;
      setDocument(loaded);
      setSummaryExpanded(false);
      setLayer(preferredLayer);
      setTextSize(preferredSize);
      setReaderKey(value => value + 1);
      setDocumentLoading(false);
      props.onPage({ url: canonicalUrl, title: loaded.viTitle, uid: loaded.uid });
      props.onNavigation(true);
      if (saved) {
        const segmentIndex = loaded.segments.findIndex(segment => segment.id === saved!.segmentId);
        const fallbackIndex = Math.round(saved.scrollRatio * Math.max(0, loaded.segments.length - 1));
        const index = segmentIndex >= 0 ? segmentIndex : fallbackIndex;
        setTimeout(() => {
          if (request === navigationRequest.current && loaded.segments.length > 0) {
            list.current?.scrollToIndex({ index: Math.min(index, loaded.segments.length - 1), animated: false, viewPosition: 0.12 });
          }
        }, 120);
      } else {
        list.current?.scrollToOffset({ offset: 0, animated: false });
      }
      return true;
    } catch (error) {
      if (request === navigationRequest.current) {
        setDocumentLoading(false);
        setViewError(error instanceof Error ? error.message : 'Không mở được bài kinh đã lưu.');
        props.onNavigation(false);
      }
      return false;
    }
  }, [data, props.getReading, props.onError, props.onNavigation, props.onPage, props.siteUrl]);

  const closeDocument = useCallback(() => {
    navigationRequest.current++;
    if (saveTimer.current) clearTimeout(saveTimer.current);
    saveTimer.current = null;
    saveVisiblePosition();
    currentDoc.current = null;
    visibleSegment.current = null;
    setDocument(null);
    setDocumentLoading(false);
    setAudioSheetVisible(false);
    setAudioVersions([]);
    setViewError(null);
    props.onPage({ url: props.siteUrl, title: 'Thư viện', uid: null });
    props.onNavigation(false);
  }, [props.onNavigation, props.onPage, props.siteUrl, saveVisiblePosition]);

  useImperativeHandle(ref, () => ({
    capture: async () => {
      if (saveTimer.current) clearTimeout(saveTimer.current);
      saveTimer.current = null;
      return saveVisiblePosition();
    },
    goBack: closeDocument,
    navigate: async (url, position) => {
      const route = routeFromUrl(url, props.siteUrl);
      if (!route) {
        setViewError('Chỉ có các bài kinh trong năm bộ Nikāya được lưu trên thiết bị.');
        return false;
      }
      return openDocument(route.collection, route.uid, position);
    },
    reload: () => {
      const activeDoc = currentDoc.current;
      if (activeDoc) void openDocument(activeDoc.collection, activeDoc.uid);
    },
    suspend: closeDocument,
  }), [closeDocument, openDocument, props.siteUrl, saveVisiblePosition]);

  useEffect(() => {
    if (!data) return;
    const trimmed = query.trim();
    if (!trimmed) {
      void data.getCatalog().then(result => setCatalog(result.collections
        .find(item => item.code === selectedCollection)?.documents ?? []));
      setSearching(false);
      return;
    }
    let cancelled = false;
    const timer = setTimeout(() => {
      setSearching(true);
      void data.search(trimmed).then(results => {
        if (!cancelled) setCatalog(results);
      }).catch(error => {
        if (!cancelled) setViewError(error instanceof Error ? error.message : 'Không tìm được trong thư viện.');
      }).finally(() => { if (!cancelled) setSearching(false); });
    }, 180);
    return () => { cancelled = true; clearTimeout(timer); };
  }, [data, query, selectedCollection]);

  useEffect(() => {
    if (!props.active) {
      if (saveTimer.current) clearTimeout(saveTimer.current);
      saveTimer.current = null;
      saveVisiblePosition();
    }
  }, [props.active, saveVisiblePosition]);
  useEffect(() => () => { if (saveTimer.current) clearTimeout(saveTimer.current); }, []);

  const openAudioChoices = useCallback(async () => {
    if (!data || !document) return;
    setAudioLoading(true);
    try {
      const playlist = await data.getAudioPlaylist(document.collection);
      const track = playlist.find(item => item.uid === document.uid);
      if (!track?.versions.length) {
        setViewError('Bản audio của bài này chưa có trên website.');
        return;
      }
      setAudioVersions(track.versions);
      setAudioSheetVisible(true);
    } catch (error) {
      setViewError(error instanceof Error ? error.message : 'Không mở được danh sách audio.');
    } finally { setAudioLoading(false); }
  }, [data, document]);

  const startAudio = useCallback(async (versionId: OfflineAudioTrack['versions'][number]['id']) => {
    if (!data || !document) return;
    try {
      const playlist = await data.getAudioPlaylist(document.collection);
      const startIndex = playlist.findIndex(item => item.uid === document.uid);
      const current = playlist[startIndex];
      const version = current?.versions.find(item => item.id === versionId);
      if (!current || !version) throw new Error('Bản audio đã chọn không còn trong danh sách.');
      const track: NativeTrack = {
        uid: document.uid, title: document.viTitle,
        pageUrl: pageUrl(props.siteUrl, document.collection, document.uid), version,
      };
      setAudioSheetVisible(false);
      props.onAudio(track);
    } catch (error) {
      setViewError(error instanceof Error ? error.message : 'Không phát được audio.');
    }
  }, [data, document, props.onAudio, props.siteUrl]);

  const onViewableItemsChanged = useRef(({ viewableItems }: {
    viewableItems: ReadonlyArray<{ item: CanonSegment | null; isViewable: boolean }>;
  }) => {
    const first = viewableItems.find(token => token.isViewable && token.item);
    if (first?.item?.id && first.item.id !== visibleSegment.current) {
      visibleSegment.current = first.item.id;
      scheduleSaveRef.current?.();
    }
  }).current;
  scheduleSaveRef.current = scheduleSave;
  const viewabilityConfig = useRef({ itemVisiblePercentThreshold: 28 }).current;

  const onScroll = (event: NativeSyntheticEvent<NativeScrollEvent>) => {
    const { contentOffset, contentSize, layoutMeasurement } = event.nativeEvent;
    scrollMetrics.current = { offset: contentOffset.y, content: contentSize.height, viewport: layoutMeasurement.height };
    scheduleSave();
  };

  const activeColumn = document?.layers.find(item => item.id === layer);
  const collectionLabel = (code: CollectionCode) => collections.find(item => item.code === code)?.label ?? code.toUpperCase();

  if (documentLoading) return <View style={styles.center}><ActivityIndicator color={colors.accent} /><Text style={ui.body}>Mở bản kinh đã lưu…</Text></View>;
  if (viewError && !document) return <View style={ui.content}><EmptyState icon="alert-circle-outline" title="Chưa mở được bài kinh">{viewError}</EmptyState><Button secondary onPress={() => setViewError(null)}>Đóng</Button></View>;
  if (!data) {
    if (props.database.status === 'preparing') return <View style={styles.preparing}>
      <ActivityIndicator color={colors.accent} />
      <Text accessibilityRole="header" style={ui.sectionTitle}>Đang chuẩn bị thư viện ngoại tuyến</Text>
      <Text style={ui.body}>Lần đầu cài đặt, ứng dụng lưu toàn bộ kinh văn và mục lục trên thiết bị.</Text>
      <ProgressBar value={props.database.progress} />
      <Text style={ui.small}>{Math.round(props.database.progress * 100)}%</Text>
    </View>;
    if (props.database.status === 'error') return <View style={ui.content}>
      <EmptyState icon="cloud-offline-outline" title="Thư viện chưa sẵn sàng">{props.database.message}</EmptyState>
      <Button onPress={props.database.retry}>Thử chuẩn bị lại</Button>
    </View>;
    return null;
  }

  if (!document) return <View style={styles.library}>
    <View style={styles.libraryIntro}>
      <Text style={ui.eyebrow}>THƯ VIỆN ĐÃ LƯU TRÊN MÁY</Text>
      <Text style={ui.sectionTitle}>Năm bộ Nikāya</Text>
      <Text style={ui.small}>{query.trim() ? 'Kết quả trong toàn bộ bản văn.' : `${catalog.length.toLocaleString('vi-VN')} bài trong mục đang chọn.`} Tìm kiếm ngoại tuyến.</Text>
    </View>
    <TextInput value={query} onChangeText={setQuery} accessibilityLabel="Tìm trong toàn bộ kinh văn"
      placeholder="Tìm từ Pāli, English hoặc tiếng Việt" placeholderTextColor={colors.muted}
      returnKeyType="search" clearButtonMode="while-editing" style={styles.search} />
    {!query.trim() && <View style={styles.collectionTabs} accessibilityRole="tablist">
      {collections.map(item => <Pressable key={item.code} accessibilityRole="tab" accessibilityLabel={item.label}
        accessibilityState={{ selected: item.code === selectedCollection }} onPress={() => setSelectedCollection(item.code)}
        style={[styles.collectionTab, item.code === selectedCollection && styles.collectionTabSelected]}>
        <Text style={[styles.collectionLabel, item.code === selectedCollection && styles.collectionLabelSelected]}>{item.short}</Text>
      </Pressable>)}
    </View>}
    {searching && <View style={styles.searching}><ActivityIndicator size="small" color={colors.accent} /><Text style={ui.small}>Tìm trong văn bản…</Text></View>}
    <FlatList<OfflineCatalogItem> data={catalog} keyExtractor={item => `${item.collection}/${item.uid}`}
      contentContainerStyle={styles.listContent} keyboardShouldPersistTaps="handled"
      ListEmptyComponent={<EmptyState icon="search-outline" title={query.trim() ? 'Không có kết quả' : 'Mục này chưa có bài'}>Thử từ khóa khác hoặc chọn một bộ kinh khác.</EmptyState>}
      renderItem={({ item }) => <Pressable accessibilityRole="button" accessibilityLabel={`Mở ${item.uid.toUpperCase()} ${item.title}`}
        onPress={() => void openDocument(item.collection, item.uid)} style={({ pressed }) => [styles.suttaRow, pressed && ui.pressed]}>
        <View style={styles.rowMeta}><Text style={ui.eyebrow}>{item.uid.toUpperCase()}</Text>
          {query.trim() && <Text style={ui.small}>{collectionLabel(item.collection)}</Text>}
        </View>
        <View style={ui.grow}><Text style={styles.suttaTitle}>{item.title}</Text>
          <Text style={ui.small}>{item.segmentCount.toLocaleString('vi-VN')} đoạn · {statusLabel[item.status] ?? 'Bản chưa soát'}</Text>
        </View>
        <Icon name="chevron-forward-outline" size={18} />
      </Pressable>} />
  </View>;

  const layers = document.layers;
  return <View style={styles.reader}>
    <FlatList<CanonSegment> key={`${document.collection}/${document.uid}/${readerKey}`} ref={list}
      data={document.segments} keyExtractor={segment => segment.id} onScroll={onScroll} scrollEventThrottle={250}
      onViewableItemsChanged={onViewableItemsChanged} viewabilityConfig={viewabilityConfig}
      onScrollToIndexFailed={({ index }) => setTimeout(() => list.current?.scrollToIndex({ index, animated: false, viewPosition: 0.12 }), 100)}
      initialNumToRender={12} maxToRenderPerBatch={12} windowSize={7} removeClippedSubviews
      contentContainerStyle={styles.segmentList}
      ListHeaderComponent={<View style={styles.readerHeader}>
        <Text style={ui.eyebrow}>{collectionLabel(document.collection)} · {document.uid.toUpperCase()}</Text>
        {document.paliTitle && <Text style={styles.paliTitle}>{document.paliTitle}</Text>}
        <View style={styles.readerMeta}><Text style={styles.status}>{statusLabel[document.status] ?? 'Bản nháp'}</Text>
          <Text style={ui.small}>{document.segments.length.toLocaleString('vi-VN')} đoạn Pāli</Text>
        </View>
        <View style={styles.layerTabs} accessibilityRole="tablist">
          {columns.map(item => {
            const excluded = Boolean(document.offlineExcludedLayers?.[item.id]);
            return <Pressable key={item.id} accessibilityRole="tab"
              accessibilityLabel={excluded ? `${item.label}, không có trong gói ngoại tuyến vì chưa xác nhận quyền phân phối` : item.label}
              accessibilityState={{ selected: layer === item.id, disabled: excluded }} disabled={excluded}
              onPress={() => { setLayer(item.id); currentLayer.current = item.id; scheduleSave(); }}
              style={[styles.layerTab, layer === item.id && styles.layerTabSelected, excluded && styles.layerTabDisabled]}>
              <Text style={[styles.layerLabel, layer === item.id && styles.layerLabelSelected, excluded && styles.layerLabelDisabled]}>{item.label}{excluded ? ' · online' : ''}</Text>
            </Pressable>;
          })}
        </View>
        {document.offlineExcludedLayers?.viCurrent && <Text style={ui.small}>
          Bản Việt hiện hành không có trong gói ngoại tuyến vì nguồn đã ghim chưa xác nhận quyền phân phối. Có thể mở trang web khi có mạng.
        </Text>}
        {activeColumn && <View style={styles.layerCredit}>
          <Text style={styles.layerTitle}>{activeColumn.title} · {activeColumn.standing === 'authority' ? 'nguồn chuẩn' : activeColumn.standing === 'reference' ? 'tham khảo' : 'bản dự án'}</Text>
          {!!activeColumn.credit && <Text style={ui.small}>{activeColumn.credit}</Text>}
          {!!activeColumn.note && <Text style={ui.small}>{activeColumn.note}</Text>}
        </View>}
        {document.summary && <>
          <Pressable accessibilityRole="button" accessibilityState={{ expanded: summaryExpanded }}
            onPress={() => setSummaryExpanded(value => !value)} style={styles.summaryToggle}>
            <Text style={[ui.small, ui.grow]}>Tóm tắt &amp; diễn giải</Text>
            <Icon name={summaryExpanded ? 'chevron-up-outline' : 'chevron-down-outline'} size={18} />
          </Pressable>
          {summaryExpanded && <View style={styles.summary}><Text style={ui.body}>{document.summary}</Text></View>}
        </>}
        {document.segments.length === 0 && <EmptyState icon="document-text-outline" title="Chưa có đoạn văn">Nguồn Pāli của bài này chưa được đồng bộ.</EmptyState>}
        {!!viewError && <View style={ui.warning}><Text accessibilityRole="alert" style={ui.warningText}>{viewError}</Text><Button secondary onPress={() => setViewError(null)}>Đóng</Button></View>}
        <View style={styles.readerActions}>
          <View style={styles.textSize}><Pressable accessibilityRole="button" accessibilityLabel="Giảm cỡ chữ" onPress={() => setTextSize(value => Math.max(0, value - 1))} style={styles.sizeButton}><Text style={ui.body}>A−</Text></Pressable>
            <Pressable accessibilityRole="button" accessibilityLabel="Tăng cỡ chữ" onPress={() => setTextSize(value => Math.min(4, value + 1))} style={styles.sizeButton}><Text style={ui.body}>A+</Text></Pressable>
          </View>
          {document.segments.length > 0 && <Button secondary icon="headset-outline" onPress={() => void openAudioChoices()} disabled={audioLoading}>
            {audioLoading ? 'Đang mở audio…' : 'Nghe'}
          </Button>}
        </View>
      </View>}
      renderItem={({ item }) => <SegmentRow segment={item} layer={layer} textSize={textSize} />}
    />
    <Modal visible={audioSheetVisible} animationType="slide" presentationStyle="pageSheet" onRequestClose={() => setAudioSheetVisible(false)}>
      <SafeAreaView style={ui.page}>
        <View style={styles.audioHeader}><Text style={ui.eyebrow}>BẢN NGHE</Text>
          <Pressable accessibilityRole="button" accessibilityLabel="Đóng danh sách bản nghe" onPress={() => setAudioSheetVisible(false)} style={styles.close}><Icon name="close-outline" /></Pressable>
        </View>
        <View style={ui.content}>
          <Text accessibilityRole="header" style={ui.sectionTitle}>{document.uid.toUpperCase()} · {document.viTitle}</Text>
          <Text style={ui.small}>Audio phát trực tuyến, cần kết nối Internet.</Text>
          {audioVersions.map(version => <Pressable key={version.id} accessibilityRole="button"
            accessibilityLabel={`Phát ${version.label}`} onPress={() => void startAudio(version.id)}
            style={({ pressed }) => [ui.card, pressed && ui.pressed]}>
            <View style={ui.row}><Text style={[ui.body, ui.grow]}>{version.label}</Text><Icon name="play" size={18} /></View>
            <Text style={ui.small}>{clock(version.duration_seconds)} · {version.review_status === 'pending' ? 'Chờ nghe duyệt' : 'Đã duyệt'}</Text>
            <Text style={ui.small}>{version.description}</Text>
          </Pressable>)}
        </View>
      </SafeAreaView>
    </Modal>
  </View>;
});

function SegmentRow({ segment, layer, textSize }: {
  segment: CanonSegment; layer: CanonLayerId; textSize: number;
}) {
  const [commentExpanded, setCommentExpanded] = useState(false);
  const content = layer === 'pali' ? segment.pali : layer === 'english' ? segment.en
    : layer === 'viCurrent' ? segment.viCurrent : segment.vi;
  const number = segment.id.slice(segment.id.indexOf(':') + 1).split('.');
  const heading = number[0] === '0' || number[number.length - 1] === '0' || number[number.length - 2] === '0';
  const scale = [0.9, 1, 1.1, 1.2, 1.35][textSize];
  return <View style={styles.segmentRow} accessibilityLabel={`Đoạn ${segment.id}`}>
    <Text style={styles.segmentNumber}>{segment.id.slice(segment.id.indexOf(':') + 1)}</Text>
    <Text style={[styles.segmentText, heading && styles.segmentHeading, { fontSize: 18 * scale, lineHeight: 35 * scale }]}>
      {content?.trim() ? content : <Text style={styles.missing}>{absenceText(layer, segment)}</Text>}
    </Text>
    {layer === 'english' && segment.enFrom === 'english-project' && <Text style={styles.fillLabel}>Bản lấp của dự án</Text>}
    {layer === 'vi' && segment.commentVi && <View style={styles.commentBlock}>
      <Pressable accessibilityRole="button" accessibilityState={{ expanded: commentExpanded }}
        accessibilityLabel={commentExpanded ? 'Thu gọn ghi chú' : 'Mở ghi chú'}
        onPress={() => setCommentExpanded(value => !value)} style={styles.commentToggle}>
        <Text style={styles.commentLabel}>{commentExpanded ? 'Thu gọn ghi chú' : 'Ghi chú'}</Text>
        <Icon name={commentExpanded ? 'chevron-up-outline' : 'chevron-down-outline'} size={16} />
      </Pressable>
      {commentExpanded && <Text style={styles.comment}>{segment.commentVi}</Text>}
    </View>}
  </View>;
}

const styles = StyleSheet.create({
  center: { flex: 1, alignItems: 'center', justifyContent: 'center', gap: 12, padding: 24 },
  preparing: { flex: 1, justifyContent: 'center', gap: 16, padding: 24, maxWidth: 620, width: '100%', alignSelf: 'center' },
  library: { flex: 1 },
  libraryIntro: { paddingHorizontal: 24, paddingTop: 18, paddingBottom: 8, gap: 4 },
  search: { marginHorizontal: 20, marginVertical: 12, minHeight: 48, paddingHorizontal: 14, borderRadius: 4,
    borderWidth: 1, borderColor: colors.border, color: colors.ink, fontSize: 15, backgroundColor: colors.surface },
  collectionTabs: { flexDirection: 'row', gap: 4, paddingHorizontal: 16, paddingBottom: 8 },
  collectionTab: { flex: 1, minHeight: 44, alignItems: 'center', justifyContent: 'center', borderRadius: 4 },
  collectionTabSelected: { backgroundColor: colors.accentSoft },
  collectionLabel: { color: colors.muted, fontSize: 13, fontWeight: '600' },
  collectionLabelSelected: { color: colors.accent },
  searching: { flexDirection: 'row', justifyContent: 'center', gap: 8, paddingVertical: 8 },
  listContent: { paddingHorizontal: 16, paddingBottom: 24 },
  suttaRow: { minHeight: 68, flexDirection: 'row', alignItems: 'center', gap: 12, paddingHorizontal: 10, paddingVertical: 10,
    borderBottomWidth: StyleSheet.hairlineWidth, borderBottomColor: colors.line },
  rowMeta: { width: 54, gap: 2 },
  suttaTitle: { color: colors.ink, fontFamily: 'serif', fontSize: 17, lineHeight: 24 },
  reader: { flex: 1, backgroundColor: colors.paper },
  segmentList: { paddingHorizontal: 22, paddingBottom: 40 },
  readerHeader: { paddingTop: 10, paddingBottom: 14, gap: 8 },
  paliTitle: { color: colors.muted, fontFamily: 'serif', fontSize: 17, lineHeight: 27, fontStyle: 'italic' },
  readerMeta: { flexDirection: 'row', alignItems: 'center', gap: 10, flexWrap: 'wrap' },
  status: { color: colors.accent, backgroundColor: colors.accentSoft, fontSize: 12, paddingHorizontal: 8, paddingVertical: 5, borderRadius: 4 },
  summary: { gap: 6, padding: 14, backgroundColor: colors.soft, borderRadius: 4 },
  summaryToggle: { minHeight: 44, flexDirection: 'row', alignItems: 'center', gap: 10, paddingHorizontal: 10, backgroundColor: colors.soft, borderRadius: 4 },
  layerTabs: { flexDirection: 'row', flexWrap: 'wrap', gap: 4 },
  layerTab: { minHeight: 44, paddingHorizontal: 11, justifyContent: 'center', borderRadius: 4 },
  layerTabSelected: { backgroundColor: colors.accentSoft },
  layerLabel: { color: colors.muted, fontSize: 13 },
  layerLabelSelected: { color: colors.accent, fontWeight: '600' },
  layerTabDisabled: { opacity: 0.6 },
  layerLabelDisabled: { color: colors.muted },
  layerCredit: { gap: 4, paddingTop: 4 },
  layerTitle: { color: colors.ink, fontSize: 13, fontWeight: '600' },
  readerActions: { flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', gap: 12 },
  textSize: { flexDirection: 'row', gap: 4 },
  sizeButton: { minWidth: 44, minHeight: 44, alignItems: 'center', justifyContent: 'center', borderRadius: 4, backgroundColor: colors.soft },
  segmentRow: { paddingVertical: 14, borderTopWidth: StyleSheet.hairlineWidth, borderColor: colors.line, gap: 7 },
  segmentNumber: { color: colors.muted, fontSize: 11, fontFamily: 'monospace' },
  segmentText: { color: colors.ink, fontFamily: 'serif', lineHeight: 35 },
  segmentHeading: { fontWeight: '600' },
  missing: { color: colors.warning, fontFamily: 'sans-serif', fontSize: 14, fontStyle: 'italic' },
  fillLabel: { alignSelf: 'flex-start', color: colors.warning, backgroundColor: colors.warningSoft, fontSize: 11, paddingHorizontal: 7, paddingVertical: 4, borderRadius: 3 },
  commentBlock: { gap: 2 },
  commentToggle: { minHeight: 44, flexDirection: 'row', alignItems: 'center', gap: 6, paddingHorizontal: 4 },
  commentLabel: { color: colors.muted, fontSize: 12 },
  comment: { color: colors.muted, fontSize: 13, lineHeight: 21, paddingLeft: 10, borderLeftWidth: 2, borderColor: colors.line },
  audioHeader: { minHeight: 56, flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', paddingHorizontal: 20, borderBottomWidth: 1, borderColor: colors.line },
  close: { minWidth: 44, minHeight: 44, justifyContent: 'center', alignItems: 'center' },
});
