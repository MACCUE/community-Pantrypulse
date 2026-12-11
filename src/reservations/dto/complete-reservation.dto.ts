import { IsString, Length, Matches } from 'class-validator';

export class CompleteReservationDto {
  @IsString()
  @Length(6, 6)
  @Matches(/^[A-F0-9]{6}$/i)
  pickupCode: string;
}
