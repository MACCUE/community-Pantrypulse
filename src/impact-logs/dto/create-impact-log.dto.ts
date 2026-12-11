import { IsNotEmpty, IsNumber, IsOptional, IsString, Min } from 'class-validator';

export class CreateImpactLogDto {
  @IsString()
  @IsNotEmpty()
  listingId: string;

  @IsString()
  @IsOptional()
  reservationId?: string;

  @IsNumber()
  @Min(0)
  estimatedKgSaved: number;

  @IsNumber()
  @Min(0)
  estimatedMealsEquiv: number;
}