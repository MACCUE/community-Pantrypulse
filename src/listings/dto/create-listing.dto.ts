import {
  IsDateString,
  IsInt,
  IsNotEmpty,
  IsOptional,
  IsString,
  Min,
  MinLength,
} from 'class-validator';

export class CreateListingDto {
  @IsString()
  @IsNotEmpty()
  donorId: string;

  @IsDateString()
  expiresAt: string;

  @IsString()
  @IsNotEmpty()
  @MinLength(2)
  title: string;

  @IsString()
  @IsOptional()
  description?: string;

  @IsString()
  @IsNotEmpty()
  category: string;

  @IsInt()
  @Min(1)
  totalQuantity: number;

  @IsInt()
  @IsOptional()
  @Min(0)
  remainingQuantity?: number;

  @IsString()
  @IsNotEmpty()
  unit: string;

  @IsDateString()
  pickupStart: string;

  @IsDateString()
  pickupEnd: string;
}