import { useFocusEffect } from 'expo-router';
import { useCallback, useState } from 'react';
import { ActivityIndicator, Pressable, StyleSheet, Text, TextInput, View } from 'react-native';

import { type MobileReportAuth } from '@/services/reportes';
import { listReaperturas, requestReapertura, type SolicitudReapertura } from '@/services/seguimiento';

const labels = { PENDIENTE: 'Pendiente', APROBADA: 'Aprobada', RECHAZADA: 'Rechazada' };

export function ReaperturasReporte({ auth, reporteId }: { auth: MobileReportAuth; reporteId: string }) {
  const [rows, setRows] = useState<SolicitudReapertura[]>([]);
  const [canRequest, setCanRequest] = useState(false);
  const [motivo, setMotivo] = useState('');
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [confirming, setConfirming] = useState(false);

  const load = useCallback(async () => {
    setError('');
    setLoading(true);
    try {
      const data = await listReaperturas(auth, reporteId);
      setRows(data.items);
      setCanRequest(data.puede_solicitar);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'No pudimos consultar las solicitudes.');
    } finally {
      setLoading(false);
    }
  }, [auth, reporteId]);

  useFocusEffect(useCallback(() => { void load(); }, [load]));

  async function submit() {
    if (busy || !motivo.trim()) return;
    setBusy(true);
    setError('');
    setNotice('');
    try {
      await requestReapertura(auth, reporteId, motivo.trim());
      setMotivo('');
      setConfirming(false);
      setNotice('Solicitud de reapertura registrada.');
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'No pudimos solicitar la reapertura.');
    } finally {
      setBusy(false);
    }
  }

  return (
    <View style={styles.area}>
      <Text accessibilityRole="header" style={styles.heading}>Solicitudes de reapertura</Text>
      {loading && <ActivityIndicator accessibilityLabel="Cargando solicitudes" color="#17634e" />}
      {!!error && <Text accessibilityRole="alert" style={styles.error}>{error}</Text>}
      {!!notice && <Text accessibilityLiveRegion="polite" style={styles.text}>{notice}</Text>}
      {!loading && !error && rows.length === 0 && <Text style={styles.text}>No hay solicitudes de reapertura.</Text>}
      {rows.map((item) => (
        <View style={styles.row} key={item.id}>
          <Text style={styles.heading}>{labels[item.estado]}</Text>
          <Text style={styles.text}>{new Date(item.solicitada_en).toLocaleString('es-CO')}</Text>
          <Text style={styles.text}>Motivo de solicitud: {item.motivo}</Text>
          {!!item.motivo_decision && <Text style={styles.text}>Motivo de decisión: {item.motivo_decision}</Text>}
        </View>
      ))}
      {!loading && canRequest && <>
        {confirming ? <>
          <Text style={styles.heading}>Confirmar solicitud de reapertura</Text>
          <Text style={styles.text}>El reporte seguirá cerrado hasta que un funcionario revise tu solicitud.</Text>
          <Text style={styles.text}>Motivo: {motivo.trim()}</Text>
          <Pressable accessibilityRole="button" accessibilityState={{ busy, disabled: busy }}
            disabled={busy} style={styles.button} onPress={() => void submit()}>
            <Text style={styles.buttonText}>{busy ? 'Guardando…' : 'Confirmar solicitud'}</Text>
          </Pressable>
          <Pressable accessibilityRole="button" disabled={busy} style={styles.back} onPress={() => setConfirming(false)}>
            <Text style={styles.heading}>Volver al motivo</Text>
          </Pressable>
        </> : <>
          <Text style={styles.text}>Motivo de reapertura *</Text>
          <TextInput accessibilityLabel="Motivo de reapertura" value={motivo} onChangeText={setMotivo}
            multiline maxLength={1000} style={styles.input} />
          <Pressable accessibilityRole="button" accessibilityState={{ disabled: !motivo.trim() }}
            disabled={!motivo.trim()} style={styles.button} onPress={() => setConfirming(true)}>
            <Text style={styles.buttonText}>Solicitar reapertura</Text>
          </Pressable>
        </>}
      </>}
    </View>
  );
}

const styles = StyleSheet.create({
  area: { paddingTop: 12, gap: 8 },
  row: { backgroundColor: '#f3f7f3', borderRadius: 8, padding: 10, gap: 4 },
  heading: { color: '#173d35', fontWeight: '700' },
  text: { color: '#314f45' },
  error: { color: '#8b2626' },
  input: { color: '#173d35', minHeight: 72, padding: 10, borderWidth: 1, borderColor: '#cbdad0', borderRadius: 8 },
  button: { backgroundColor: '#17634e', minHeight: 44, alignSelf: 'flex-start', justifyContent: 'center', paddingHorizontal: 14, borderRadius: 8 },
  back: { minHeight: 44, justifyContent: 'center', alignSelf: 'flex-start' },
  buttonText: { color: '#fff', fontWeight: '700' },
});
