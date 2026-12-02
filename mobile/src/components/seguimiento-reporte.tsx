import { useFocusEffect } from 'expo-router';
import { useCallback, useRef, useState } from 'react';
import { ActivityIndicator, Alert, Pressable, StyleSheet, Text, TextInput, View } from 'react-native';

import { type MobileReportAuth } from '@/services/reportes';
import { getSeguimiento, responderSolicitud, valorarReporte, type SeguimientoCiudadano } from '@/services/seguimiento';

type Props = { auth: MobileReportAuth; reporteId: string; onSaved: () => Promise<void> };

function ratingLabel(value: boolean) {
  return value ? 'Satisfactoria' : 'Insatisfactoria';
}

export function SeguimientoReporte({ auth, reporteId, onSaved }: Props) {
  const [data, setData] = useState<SeguimientoCiudadano | null>(null);
  const [reply, setReply] = useState<{ id: string; text: string } | null>(null);
  const [rating, setRating] = useState<boolean | null>(null);
  const [comment, setComment] = useState('');
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const submitting = useRef(false);

  const load = useCallback(async (isActive: () => boolean = () => true) => {
    setLoading(true);
    setError('');
    try {
      const page = await getSeguimiento(auth, reporteId);
      if (isActive()) setData(page);
    } catch (err) {
      if (isActive()) setError(err instanceof Error ? err.message : 'No pudimos consultar el seguimiento.');
    } finally {
      if (isActive()) setLoading(false);
    }
  }, [auth, reporteId]);

  useFocusEffect(useCallback(() => {
    let active = true;
    void load(() => active);
    return () => { active = false; };
  }, [load]));

  async function save(operation: () => Promise<void>, message: string) {
    if (submitting.current) return;
    submitting.current = true;
    setBusy(true);
    setError('');
    setNotice('');
    try {
      await operation();
      setNotice(message);
      await onSaved();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'No pudimos actualizar el seguimiento.');
    } finally {
      submitting.current = false;
      setBusy(false);
    }
  }

  function confirmReply() {
    if (!reply?.text.trim()) return;
    const { id, text } = reply;
    Alert.alert('Confirmar respuesta', 'Puedes responder una vez a esta solicitud.', [
      { text: 'Cancelar', style: 'cancel' },
      { text: 'Enviar', onPress: () => void save(async () => {
        const saved = await responderSolicitud(auth, reporteId, id, text.trim());
        setData((page) => page && { ...page, solicitudes_informacion: page.solicitudes_informacion.map((row) => row.id === id ? saved : row) });
        setReply(null);
      }, 'Respuesta registrada.') },
    ]);
  }

  function confirmRating() {
    if (rating === null) return;
    const selectedRating = rating;
    Alert.alert('Confirmar valoración', `Has elegido «${ratingLabel(selectedRating)}». Puedes valorar este reporte una vez.`, [
      { text: 'Cancelar', style: 'cancel' },
      { text: 'Guardar', onPress: () => void save(async () => {
        const saved = await valorarReporte(auth, reporteId, selectedRating, comment.trim());
        setData((page) => page && { ...page, validacion: saved, puede_valorar: false });
        setRating(null);
        setComment('');
      }, 'Valoración registrada.') },
    ]);
  }

  return (
    <View style={styles.area}>
      <View style={styles.actions}>
        <Text accessibilityRole="header" style={styles.heading}>Solicitudes de información</Text>
        <Pressable accessibilityRole="button" accessibilityLabel="Actualizar seguimiento" disabled={loading || busy}
          style={styles.secondary} onPress={() => { void load(); void onSaved().catch(() => setError('No pudimos actualizar el historial.')); }}>
          <Text style={styles.heading}>Actualizar</Text>
        </Pressable>
      </View>
      {loading && <ActivityIndicator accessibilityLabel="Cargando seguimiento" color="#17634e" />}
      {!!error && <Text accessibilityRole="alert" style={styles.error}>{error}</Text>}
      {!!notice && <Text accessibilityLiveRegion="polite" style={styles.text}>{notice}</Text>}
      {data?.solicitudes_informacion.length === 0 && <Text style={styles.text}>No hay solicitudes de información.</Text>}
      {data?.solicitudes_informacion.map((item) => (
        <View style={styles.row} key={item.id}>
          <Text style={styles.heading}>{new Date(item.solicitada_en).toLocaleString('es-CO')}</Text>
          <Text style={styles.text}>{item.texto}</Text>
          {item.respuesta !== null ? <>
            <Text style={styles.heading}>Tu respuesta</Text>
            <Text style={styles.text}>{item.respuesta}</Text>
            {item.respondida_en && <Text style={styles.text}>{new Date(item.respondida_en).toLocaleString('es-CO')}</Text>}
          </> : reply?.id === item.id ? <>
            <Text style={styles.heading}>Tu respuesta</Text>
            <TextInput accessibilityLabel="Respuesta a la solicitud" value={reply.text} style={styles.input}
              maxLength={1000} multiline editable={!busy} onChangeText={(text) => setReply({ id: item.id, text })} />
            <View style={styles.actions}>
              <Pressable accessibilityRole="button" disabled={busy || loading || !reply.text.trim()}
                accessibilityState={{ busy, disabled: busy || loading || !reply.text.trim() }}
                style={[styles.button, (busy || loading || !reply.text.trim()) && styles.disabled]} onPress={confirmReply}>
                <Text style={styles.buttonText}>Enviar respuesta</Text>
              </Pressable>
              <Pressable accessibilityRole="button" disabled={busy} style={styles.secondary} onPress={() => setReply(null)}>
                <Text style={styles.heading}>Cancelar</Text>
              </Pressable>
            </View>
          </> : <Pressable accessibilityRole="button" disabled={busy || loading || !!reply} style={styles.secondary}
            onPress={() => setReply({ id: item.id, text: '' })}>
            <Text style={styles.heading}>Responder solicitud</Text>
          </Pressable>}
        </View>
      ))}
      {(data?.validacion || data?.puede_valorar) && <View style={styles.row}>
        <Text accessibilityRole="header" style={styles.heading}>Valoración ciudadana</Text>
        {data.validacion ? <>
          <Text style={styles.text}>{ratingLabel(data.validacion.satisfactoria)}</Text>
          {!!data.validacion.comentario && <Text style={styles.text}>{data.validacion.comentario}</Text>}
        </> : <>
          <Text style={styles.text}>¿Cómo valoras la atención de este reporte?</Text>
          <View style={styles.actions}>
            {[true, false].map((option) => (
              <Pressable key={String(option)} accessibilityRole="radio" accessibilityState={{ checked: rating === option, disabled: busy || loading }}
                disabled={busy || loading} style={rating === option ? styles.button : styles.secondary} onPress={() => setRating(option)}>
                <Text style={rating === option ? styles.buttonText : styles.heading}>{ratingLabel(option)}</Text>
              </Pressable>
            ))}
          </View>
          <Text style={styles.text}>Comentario opcional</Text>
          <TextInput accessibilityLabel="Comentario opcional" value={comment} onChangeText={setComment}
            style={styles.input} multiline maxLength={1000} editable={!busy} />
          <Pressable accessibilityRole="button" disabled={busy || loading || rating === null}
            accessibilityState={{ busy, disabled: busy || loading || rating === null }}
            style={[styles.button, (busy || loading || rating === null) && styles.disabled]} onPress={confirmRating}>
            <Text style={styles.buttonText}>Guardar valoración</Text>
          </Pressable>
        </>}
      </View>}
    </View>
  );
}

const styles = StyleSheet.create({
  area: { paddingTop: 12, gap: 8 },
  row: { backgroundColor: '#f3f7f3', borderRadius: 8, padding: 10, gap: 6 },
  actions: { flexDirection: 'row', alignItems: 'center', flexWrap: 'wrap', gap: 8 },
  heading: { color: '#173d35', fontWeight: '700' },
  text: { color: '#314f45' },
  error: { color: '#8b2626' },
  input: { color: '#173d35', minHeight: 72, padding: 10, borderWidth: 1, borderColor: '#a3b5aa', borderRadius: 8 },
  button: { backgroundColor: '#17634e', minHeight: 44, alignSelf: 'flex-start', justifyContent: 'center', paddingHorizontal: 14, borderRadius: 8 },
  secondary: { backgroundColor: '#e4efe7', minHeight: 44, alignSelf: 'flex-start', justifyContent: 'center', paddingHorizontal: 12, borderRadius: 8 },
  disabled: { backgroundColor: '#4e6f65' },
  buttonText: { color: '#fff', fontWeight: '700' },
});
