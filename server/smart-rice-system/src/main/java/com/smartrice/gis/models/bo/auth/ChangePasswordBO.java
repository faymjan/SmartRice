package com.smartrice.gis.models.bo.auth;

import jakarta.validation.constraints.NotBlank;
import lombok.AllArgsConstructor;
import lombok.Data;
import lombok.NoArgsConstructor;

import java.io.Serializable;

@Data
@NoArgsConstructor
@AllArgsConstructor
public class ChangePasswordBO implements Serializable {
    @NotBlank(message = "encryptedNewPassword is required")
    private String encryptedNewPassword;

    @NotBlank(message = "encryptedConfirmPassword is required")
    private String encryptedConfirmPassword;
}
