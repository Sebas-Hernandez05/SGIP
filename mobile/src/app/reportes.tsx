import * as ImagePicker from 'expo-image-picker';
import * as Location from 'expo-location';
import { Link, useFocusEffect, useLocalSearchParams } from 'expo-router';
import { useCallback, useState } from 'react';
import {
  ActivityIndicator, Image, Platform, Pressable, ScrollView, StyleSheet, Text, TextInput, View,
} from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';

import { ReaperturasReporte } from '@/components/reaperturas-reporte';
import { SeguimientoReporte } from '@/components/seguimiento-reporte';
import { resolveMobileReportAuth } from '@/services/report-session';

import {
  addMobileReportComment, authHeaders, createMobileReport, evidenceImageUrl, getMobileReportDetail,
  listMyMobileReports, type MobileReportAuth, type MobileReportDetail, type MobileReportSummary,
} from '@/services/reportes';

const historyLabels: Partial<Record<string, string>> = {
  reapertura_solicitada: 'Reapertura solicitada',
  reapertura_aprobada: 'Reapertura aprobada',
  reapertura_rechazada: 'Reapertura rechazada',
  informacion_solicitada: 'Información solicitada',
  informacion_respondida: 'Respuesta de seguimiento registrada',
  resolucion_confirmada: 'Resolución confirmada',
  reporte_cerrado: 'Reporte cerrado',
  validacion_ciudadana: 'Valoración ciudadana registrada',
};

export default function MobileReportsScreen() {
  const { reporteId } = useLocalSearchParams<{ reporteId?: string }>();
  const [items, setItems] = useState<MobileReportSummary[]>([]);
  const [detail, setDetail] = useState<MobileReportDetail | null>(null);
  const [sessionAuth, setSessionAuth] = useState<MobileReportAuth | null>(null);
  const [loading, setLoading] = useState(true);
  const [creating, setCreating] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');

  const [ubicacion, setUbicacion] = useState('');
  const [descripcion, setDescripcion] = useState('');
  const [coords, setCoords] = useState<{ lat: number; lng: number } | null>(null);
  const [photo, setPhoto] = useState<{ uri: string; name: string; type: string } | null>(null);
  const [commentText, setCommentText] = useState('');

  const refreshDetail = useCallback(async (auth: MobileReportAuth, id: string) => {
    const updated = await getMobileReportDetail(auth, id);
    setDetail((current) => current?.id === id ? updated : current);
    setItems((current) => current.map((item) => item.id === id ? updated : item));
  }, []);

  const loadReports = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      const auth = await resolveMobileReportAuth();
      setSessionAuth(auth);
      if (!auth) {
        setError('Inicia sesión como ciudadano para consultar o registrar reportes.');
        setItems([]);
        return;
      }
      const res = await listMyMobileReports(auth);
      setItems(res.items);
      if (reporteId) {
        setCreating(false);
        setDetail(await getMobileReportDetail(auth, reporteId));
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'No pudimos cargar tus reportes.');
    } finally {
      setLoading(false);
    }
  }, [reporteId]);

  useFocusEffect(useCallback(() => {
    void loadReports();
  }, [loadReports]));

  async function detectLocation() {
    setError('');
    try {
      const perm = await Location.requestForegroundPermissionsAsync();
      if (perm.status !== 'granted') {
        setError('Permiso de ubicación denegado. Escribe la dirección aproximada.');
        return;
      }
      const pos = await Location.getCurrentPositionAsync({ accuracy: Location.Accuracy.Balanced });
      setCoords({ lat: pos.coords.latitude, lng: pos.coords.longitude });
      if (!ubicacion.trim()) {
        setUbicacion(`GPS: ${pos.coords.latitude.toFixed(4)}, ${pos.coords.longitude.toFixed(4)}`);
      }
      setNotice('Ubicación aproximada capturada.');
    } catch {
      setError('No pudimos obtener la ubicación GPS. Escribe la dirección manualmente.');
    }
  }

  async function pickImage(useCamera: boolean) {
    setError('');
    try {
      const perm = useCamera
        ? await ImagePicker.requestCameraPermissionsAsync()
        : await ImagePicker.requestMediaLibraryPermissionsAsync();
      if (perm.status !== 'granted') {
        setError('Permiso requerido para adjuntar fotografía.');
        return;
      }
      const pickerOpts: ImagePicker.ImagePickerOptions = {
        mediaTypes: ['images'],
        quality: 0.7,
        exif: false,
        preferredAssetRepresentationMode: ImagePicker.UIImagePickerPreferredAssetRepresentationMode.Compatible,
      };
      const res = useCamera
        ? await ImagePicker.launchCameraAsync(pickerOpts)
        : await ImagePicker.launchImageLibraryAsync(pickerOpts);
      if (res.canceled || !res.assets[0]) return;
      const asset = res.assets[0];
      const rawMime = (asset.mimeType ?? 'image/jpeg').toLowerCase();
      setPhoto({
        uri: asset.uri,
        name: asset.fileName ?? 'evidencia.jpg',
        type: rawMime === 'image/jpg' ? 'image/jpeg' : rawMime,
      });
    } catch {
      setError('No fue posible seleccionar la fotografía.');
    }
  }

  async function submitReport() {
    if (busy) return;
    setBusy(true);
    setError('');
    setNotice('');
    try {
      const auth = await resolveMobileReportAuth();
      setSessionAuth(auth);
      if (!auth) {
        setError('Sesión no disponible.');
        return;
      }
      const fd = new FormData();
      fd.append('ubicacion_texto', ubicacion.trim());
      fd.append('descripcion', descripcion.trim());
      if (coords) {
        fd.append('latitud', String(coords.lat));
        fd.append('longitud', String(coords.lng));
      }
      if (photo) {
        if (Platform.OS === 'web') {
          const fetchedBlob = await (await fetch(photo.uri)).blob();
          const uploadBlob = fetchedBlob.type && fetchedBlob.type !== 'application/octet-stream'
            ? fetchedBlob
            : fetchedBlob.slice(0, fetchedBlob.size, photo.type);
          fd.append('foto', uploadBlob, photo.name);
        } else {
          fd.append('foto', { uri: photo.uri, name: photo.name, type: photo.type } as unknown as Blob);
        }
      }
      const created = await createMobileReport(auth, fd);
      setCreating(false);
      setUbicacion('');
      setDescripcion('');
      setCoords(null);
      setPhoto(null);
      setNotice(`Reporte ${created.codigo} registrado.`);
      setDetail(created);
      await loadReports();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'No pudimos registrar el reporte.');
    } finally {
      setBusy(false);
    }
  }

  async function openDetail(id: string) {
    setBusy(true);
    setError('');
    try {
      const auth = await resolveMobileReportAuth();
      if (!auth) return;
      setDetail(await getMobileReportDetail(auth, id));
    } catch (err) {
      setError(err instanceof Error ? err.message : 'No pudimos cargar el detalle.');
    } finally {
      setBusy(false);
    }
  }

  async function submitComment() {
    if (!detail || !commentText.trim() || busy) return;
    setBusy(true);
    setError('');
    try {
      const auth = await resolveMobileReportAuth();
      if (!auth) return;
      await addMobileReportComment(auth, detail.id, commentText.trim());
      setCommentText('');
      setDetail(await getMobileReportDetail(auth, detail.id));
    } catch (err) {
      setError(err instanceof Error ? err.message : 'No pudimos enviar el comentario.');
    } finally {
      setBusy(false);
    }
  }

  return (
    <SafeAreaView style={styles.safe} edges={['top', 'left', 'right']}>
      <View style={styles.header}>
        <View style={styles.brandRow}>
          <View style={styles.logo}><Text style={styles.logoText}>↗</Text></View>
          <Text style={styles.brand}>SGIP</Text>
        </View>
        <Link href="/notificaciones" asChild>
          <Pressable accessibilityRole="link"><Text style={styles.headerLink}>Notificaciones</Text></Pressable>
        </Link>
        <Link href="/ingresar" asChild>
          <Pressable><Text style={styles.headerLink}>Mi sesión</Text></Pressable>
        </Link>
      </View>

      <ScrollView
        style={styles.scroll}
        contentContainerStyle={styles.content}
        contentInsetAdjustmentBehavior="never"
        keyboardShouldPersistTaps="handled"
      >
        <View style={styles.rowBetween}>
          <Text style={styles.title}>Mis reportes</Text>
          <Pressable style={styles.primaryBtn} onPress={() => { setCreating(!creating); setDetail(null); }}>
            <Text style={styles.primaryBtnText}>{creating ? 'Cerrar' : '+ Reportar'}</Text>
          </Pressable>
        </View>

        {!!notice && <Text style={styles.notice}>{notice}</Text>}
        {!!error && <Text style={styles.error}>{error}</Text>}

        {creating && (
          <View style={styles.card}>
            <Text style={styles.cardTitle}>Registrar reporte (UIM-03)</Text>
            <Text style={styles.label}>Ubicación aproximada *</Text>
            <TextInput
              style={styles.input}
              value={ubicacion}
              onChangeText={setUbicacion}
              placeholder="Ej. Calle 14 # 8-20, Pereira"
              placeholderTextColor="#5a6e67"
            />
            <View style={styles.rowGap}>
              <Pressable style={styles.secondaryBtn} onPress={() => void detectLocation()}>
                <Text style={styles.secondaryBtnText}>Usar GPS</Text>
              </Pressable>
              {coords && <Text style={styles.muted}>{coords.lat.toFixed(4)}, {coords.lng.toFixed(4)}</Text>}
            </View>

            <Text style={styles.label}>Descripción (opcional si adjuntas foto)</Text>
            <TextInput
              style={[styles.input, styles.textArea]}
              multiline
              value={descripcion}
              onChangeText={setDescripcion}
              placeholder="Describe el problema urbano..."
              placeholderTextColor="#5a6e67"
            />

            <View style={styles.rowGap}>
              <Pressable style={styles.secondaryBtn} onPress={() => void pickImage(true)}>
                <Text style={styles.secondaryBtnText}>Tomar foto</Text>
              </Pressable>
              <Pressable style={styles.secondaryBtn} onPress={() => void pickImage(false)}>
                <Text style={styles.secondaryBtnText}>Galería</Text>
              </Pressable>
            </View>
            {photo && <Image source={{ uri: photo.uri }} style={styles.preview} />}

            <Pressable style={styles.primaryBtn} disabled={busy} onPress={() => void submitReport()}>
              <Text style={styles.primaryBtnText}>{busy ? 'Enviando…' : 'Enviar reporte'}</Text>
            </Pressable>
          </View>
        )}

        {detail && (
          <View style={styles.card}>
            <View style={styles.rowBetween}>
              <Text style={styles.cardTitle}>{detail.codigo} · {detail.estado_codigo}</Text>
              <Pressable onPress={() => setDetail(null)}><Text style={styles.closeLink}>Cerrar</Text></Pressable>
            </View>
            <Text style={styles.bold}>{detail.ubicacion_texto}</Text>
            <Text style={styles.body}>{detail.descripcion || 'Reporte registrado con fotografía.'}</Text>
            <Text style={styles.muted}>
              Categoría: {detail.categoria_nombre ?? 'Pendiente'} · Prioridad: {detail.prioridad_nombre ?? 'Pendiente'} · Zona: {detail.zona_nombre ?? 'Pendiente'}
            </Text>
            <Text style={styles.muted}>Evidencias: {detail.evidencias.length}</Text>
            {detail.evidencias.map((ev) => (
              <View key={ev.id} style={styles.evidenceBox}>
                {sessionAuth && ev.mime_type.startsWith('image/') && (
                  <Image
                    source={sessionAuth.canal === 'web'
                      ? { uri: evidenceImageUrl(detail.id, ev.id) }
                      : { uri: evidenceImageUrl(detail.id, ev.id), headers: authHeaders(sessionAuth) }}
                    style={styles.preview}
                    resizeMode="cover"
                  />
                )}
                <Text style={styles.muted}>{ev.nombre_archivo} ({Math.max(1, Math.round(ev.tamano_bytes / 1024))} KB)</Text>
              </View>
            ))}

            {sessionAuth && <SeguimientoReporte key={detail.id} auth={sessionAuth} reporteId={detail.id}
              onSaved={() => refreshDetail(sessionAuth, detail.id)} />}
            {sessionAuth && <ReaperturasReporte key={`reapertura-${detail.id}`} auth={sessionAuth} reporteId={detail.id} />}
            <Text style={[styles.bold, { marginTop: 12 }]}>Historial ({detail.historial.length})</Text>
            {detail.historial.map((h) => (
              <Text key={h.id} style={styles.muted}>• {historyLabels[h.operacion] ?? h.operacion} ({h.actor_nombre})</Text>
            ))}

            <Text style={[styles.bold, { marginTop: 12 }]}>Comentarios ({detail.comentarios.length})</Text>
            {detail.comentarios.map((c) => (
              <Text key={c.id} style={styles.body}>{c.autor_nombre}: {c.contenido}</Text>
            ))}
            <TextInput
              style={[styles.input, { marginTop: 8 }]}
              value={commentText}
              onChangeText={setCommentText}
              placeholder="Agregar comentario..."
              placeholderTextColor="#5a6e67"
            />
            <Pressable style={styles.secondaryBtn} disabled={busy} onPress={() => void submitComment()}>
              <Text style={styles.secondaryBtnText}>Publicar comentario</Text>
            </Pressable>
          </View>
        )}

        {loading ? (
          <ActivityIndicator color="#17634e" style={{ marginTop: 24 }} />
        ) : items.length === 0 ? (
          <View style={styles.card}><Text style={styles.muted}>No tienes reportes registrados.</Text></View>
        ) : (
          items.map((item) => (
            <Pressable key={item.id} style={styles.card} onPress={() => void openDetail(item.id)}>
              <View style={styles.rowBetween}>
                <Text style={styles.bold}>{item.codigo}</Text>
                <Text style={styles.badge}>{item.estado_codigo}</Text>
              </View>
              <Text style={styles.body}>{item.ubicacion_texto}</Text>
              <Text style={styles.muted}>
                {item.clasificacion_pendiente ? 'Clasificación pendiente' : item.categoria_nombre} · {item.total_evidencias} evid.
              </Text>
            </Pressable>
          ))
        )}
      </ScrollView>
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  safe: { flex: 1, backgroundColor: '#f3f6ef' },
  header: { backgroundColor: '#173d35', paddingHorizontal: 18, paddingVertical: 14, flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center', zIndex: 2 },
  brandRow: { flexDirection: 'row', alignItems: 'center', gap: 10 },
  logo: { width: 32, height: 32, borderRadius: 10, backgroundColor: '#d8ec91', alignItems: 'center', justifyContent: 'center' },
  logoText: { color: '#173d35', fontWeight: '800', fontSize: 18 },
  brand: { color: '#ffffff', fontWeight: '800', fontSize: 20 },
  headerLink: { color: '#d8ec91', fontWeight: '700' },
  closeLink: { color: '#17634e', fontWeight: '700' },
  scroll: { flex: 1, overflow: 'hidden' },
  content: { padding: 16, gap: 12, paddingBottom: 32 },
  evidenceBox: { marginTop: 6, gap: 4 },
  rowBetween: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center' },
  rowGap: { flexDirection: 'row', alignItems: 'center', gap: 10, marginBottom: 10 },
  title: { fontSize: 24, fontWeight: '800', color: '#173d35' },
  card: { backgroundColor: '#ffffff', borderRadius: 14, padding: 16, borderWidth: 1, borderColor: '#dce4dc', gap: 6 },
  cardTitle: { fontSize: 17, fontWeight: '700', color: '#173d35', marginBottom: 4 },
  label: { fontSize: 13, fontWeight: '600', color: '#173d35' },
  input: { borderWidth: 1, borderColor: '#bccac0', borderRadius: 8, padding: 10, backgroundColor: '#ffffff', color: '#173d35', marginBottom: 8 },
  textArea: { minHeight: 80, textAlignVertical: 'top' },
  primaryBtn: { backgroundColor: '#17634e', borderRadius: 9, paddingHorizontal: 14, paddingVertical: 11, alignItems: 'center' },
  primaryBtnText: { color: '#ffffff', fontWeight: '700' },
  secondaryBtn: { borderWidth: 1, borderColor: '#17634e', borderRadius: 9, paddingHorizontal: 12, paddingVertical: 9, alignItems: 'center' },
  secondaryBtnText: { color: '#17634e', fontWeight: '700' },
  bold: { fontWeight: '700', color: '#173d35' },
  body: { color: '#173d35' },
  muted: { color: '#60736d', fontSize: 13 },
  badge: { backgroundColor: '#e5f2e9', color: '#246344', paddingHorizontal: 8, paddingVertical: 3, borderRadius: 6, fontSize: 12, fontWeight: '700' },
  notice: { color: '#17634e', fontWeight: '700' },
  error: { color: '#a43833', fontWeight: '700' },
  preview: { width: '100%', height: 180, borderRadius: 10, marginBottom: 10 },
});
