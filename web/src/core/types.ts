import type { components } from './api-schema'

type Schemas = components['schemas']

export type SessionSummary = Schemas['SessionSummary']
export type SessionDetail = Schemas['SessionDetail']
export type SessionCreate = Schemas['SessionCreate']
export type SessionKind = Schemas['SessionKind']
export type CameraAngle = Schemas['CameraAngle']
export type PlayerPosition = Schemas['PlayerPosition']
export type Handedness = Schemas['Handedness']
export type Focus = Schemas['Focus']
export type Video = Schemas['Video']
export type ShotType = Schemas['ShotType']
export type ShotSummary = Schemas['ShotSummary']
export type Shot = Schemas['Shot']
export type Track = Schemas['Track']
export type CourtMap = Schemas['CourtMap']
export type Measurement = Schemas['Measurement']
export type MeasureKey = Schemas['MeasureKey']
export type Fix = Schemas['Fix']
export type History = Schemas['History']
export type HistoryPoint = Schemas['HistoryPoint']
export type MeasureHistory = Schemas['MeasureHistory']

/** x and y as fractions of the frame, from the top left. */
export type Point = [number, number]
